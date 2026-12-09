# Notas de estudio

Cada hito agrega una sección: qué hicimos, por qué, y tres preguntas que cada quien debe
poder contestar sin ver el código. **Otra persona distinta del autor** corre el hito y contesta.

---

## Hito 1 · El núcleo de la red (2026-11-20)

### Qué hicimos

- `src/redneuronal/red.py`: la red como listas `W[l]`, `b[l]`, `g[l]` (la posición 0 vacía porque la
  capa 0 es la entrada). Pase hacia adelante por lotes: `Z(l) = W(l) A(l−1) + b(l)`, `A(l) = g(l)(Z(l))`,
  con una **columna por observación** `k`.
- Retropropagación: `δ(L)` en la salida y `δ(l) = (W(l+1)ᵀ δ(l+1)) ⊙ g(l)'(z(l))` hacia atrás;
  `∇W(l) = δ(l) A(l−1)ᵀ / m` (error del destino por activación del origen, promediado en el lote).
- `perdida.py`: pérdida cuadrática del curso (`Σ(ŷ−y)²`, sin 1/2), entropía cruzada (extensión) y
  castigos ridge (`2μW`) y lasso (`μ sign(W)`), que pueden tocar solo algunas capas (para Q1: solo `W(1)`).
- `optimizador.py`: paso de descenso y entrenamiento por minibatch barajado.
- `gradcheck.py`: diferencias finitas centrales con `h = 1e-6` y error relativo por bloque.

### Pruebas (`make pruebas`: 24 pasan, 1 se salta)

- El hilo 2–3–2–1 reproduce todas las cifras de la página: `ŷ = 0.546`, `ℓ = 0.206`, `Ω = 2.24`,
  `δ(3) = −0.908`, `δ(1) = (−0.163, 0, −0.363)`, un paso con `η = 0.1` da `ŷ = 0.879` y `w(3)_11 = 0.744`
  (0.742 con `μ = 0.01`).
- Diferencias finitas en el hilo: peor bloque `8.9e-11` (el curso dice menor que `1e-10`). Con lasso
  queda en `1.0e-10`, por redondeo; ahí la prueba usa `1e-9`.
- Sin el factor 2 en `δ(L)`, todos los bloques dan exactamente 1/3 (ejercicio 10.1.4.5).
- Red del tamaño real `60–128–64–21` con softmax: error menor que `1e-6`; tiene 17,429 parámetros.
- Sin activaciones, la red se colapsa en `W′x + b′` (observación 10.1.2.3).
- La prueba contra PyTorch está escrita pero se salta: torch no está instalado (falta decidir si se instala).

### Por qué softmax con entropía cruzada da `δ(L) = ŷ − y` (extensión)

Con `ŷ_i = e^{z_i} / Σ_j e^{z_j}` y `ℓ = −Σ_i y_i log ŷ_i`, con `y` one-hot (`Σ_i y_i = 1`):

1. `log ŷ_i = z_i − log Σ_j e^{z_j}`, así que `ℓ = −Σ_i y_i z_i + log Σ_j e^{z_j}`.
2. `∂ℓ/∂z_m = −y_m + e^{z_m} / Σ_j e^{z_j} = ŷ_m − y_m`.

Entonces `δ(L) = ∇_{z(L)} ℓ = ŷ − y`. No se usa la fórmula `∇_a ℓ ⊙ g'(z)` del curso porque softmax
no actúa componente a componente (cada `ŷ_i` depende de todas las `z`). La prueba de diferencias
finitas sobre la red grande confirma la derivación.

### Tres preguntas (contestar sin ver el código)

1. En `W(2)` de la red 2–3–2–1, ¿qué significan las filas y las columnas, y por qué la fila 2 de
   `∇W(1) ℓ` es cero en el hilo?
2. Si olvidas el 2 en `δ(L) = 2(ŷ − y)`, ¿por qué la comprobación por diferencias finitas da 1/3 en
   **todos** los bloques, y no solo en la última capa?
3. Con `η = 0.1` y `μ = 0.01`, ¿cuánto acercan a cero un peso de 0.7 el ridge y el lasso en un paso?
   ¿Por qué lasso favorece pesos exactamente cero en el óptimo, y por qué el descenso con
   subgradiente implementado no garantiza alcanzarlos? (Esto es lo que usaremos en Q1.)

---

## Hito 2 · Datos, features y primer experimento (2026-11-20)

### Qué hicimos

- Descargamos D1 (4.8 GB, md5 verificado) y extrajimos los 21 puntos de cada foto con MediaPipe
  (`landmarks.py`): 279,716 fotos, mano detectada en el 98.7 %.
- `features.py`: corrige la proporción de la imagen (x y z vienen en la escala del ancho), espeja las
  manos izquierdas, centra en la muñeca, escala por la palma y, opcionalmente, rota. `features.js` hace
  lo mismo en el navegador y una prueba lo compara con Python.
- `evaluar.py`: F1 macro (métrica principal), MCC y exactitud, probadas contra scikit-learn.
- E1 (`resultados/e1_baselines.json`): 6 pliegues agrupados por participante, solo con la partición
  oficial de entrenamiento. La prueba oficial (participantes 18 y 20) sigue cerrada.

### Resultados de E1 (media ± desviación en 6 pliegues)

| modelo | F1 macro |
|---|---|
| clase mayoritaria | 0.004 ± 0.000 |
| regresión logística (red sin capas ocultas) | 0.870 ± 0.019 |
| kNN (k = 5) | 0.887 ± 0.023 |
| SVM RBF (15 mil fotos) | 0.931 ± 0.016 |
| red 60–128–64–21 (sin ajustar) | 0.932 ± 0.021 |

La red y el SVM empatan: la diferencia es mucho menor que la variación entre pliegues. Las capas
ocultas sí ayudan: la red supera por unos 6 puntos a la misma red sin capas ocultas. La brecha
entrenamiento–validación de la red es de unos 3 puntos (0.965 contra 0.932), y el peor pliegue es el
de los participantes 6, 8 y 17 (0.890): cambiar de persona es lo difícil.

### Tres preguntas (contestar sin ver el código)

1. ¿Por qué separamos por participante y no al azar por foto? ¿Qué número saldría inflado si no lo hiciéramos?
2. La regresión logística es «la misma red con L = 1». ¿Qué le falta para llegar a 0.93, y qué dice eso
   sobre si las letras se separan con una frontera lineal en los 60 números?
3. ¿Por qué la clase mayoritaria da F1 macro 0.004 pero exactitud 0.049? ¿Qué ventaja tiene el F1 macro
   como métrica principal?

---

## Hito 3 · Ajuste, castigo y ablaciones (2026-11-21)

### Qué hicimos

- `experimentos/comun.py`: E1, E2 y E3 usan exactamente los mismos 6 pliegues y las mismas muestras.
- E2 (`resultados/e2_ajuste.json`): rejilla de 27 configuraciones (anchos 64 / 128–64 / 256–128,
  η ∈ {0.02, 0.05, 0.1}, μ ∈ {0, 1e-4, 1e-3}), 40 épocas, con curvas medias por época.
- E3 (`resultados/e3_ablaciones.json`): con la configuración de E2, cuatro variantes del vector de entrada.
- `python -m lsm.exportar pesos modelos/pesos.json`: red preliminar entrenada con toda la partición
  oficial de entrenamiento (1 MB; `modelos/` no se sube) para probar la demo.

### E2: lo que salió

- Mejor configuración: 60–256–128–21, η = 0.1, μ = 0, época 39: F1 macro 0.942 ± 0.022. Ese número
  está **sesgado hacia arriba** (se eligió mirando estos mismos pliegues); la estimación honesta será la
  prueba oficial, que se abre una vez al final.
- Las mejores configuraciones (0.938–0.942) difieren mucho menos que la variación entre pliegues:
  es una meseta, no un ganador claro. Contra la red sin ajustar de E1 (0.932) tampoco hay una mejora
  que podamos afirmar.
- Con η = 0.1 fijo, las curvas oscilan de época a época; la «mejor época» tiene algo de suerte.
- **Castigo (Q4).** En la 60–256–128–21 con η = 0.1, a la época 40:

  | μ | pérdida entrenamiento | pérdida validación | brecha | F1 validación |
  |---|---|---|---|---|
  | 0 | 0.038 | 0.224 | 0.186 | 0.940 |
  | 1e-4 | 0.068 | 0.210 | 0.142 | 0.934 |
  | 1e-3 | 0.208 | 0.283 | 0.075 | 0.909 |

  El ridge sí achica la brecha, pero con 1e-3 la red ya no ajusta bien ni el entrenamiento y el F1 baja.
  Con estos datos, lo que separa entrenamiento de validación es el cambio de persona, no el sobreajuste
  que el ridge corrige.

### E3: ablaciones (media ± desviación, 6 pliegues)

| entrada | F1 macro | pliegues en que pierde contra la base |
|---|---|---|
| x, y, z sin rotar (60), la base | 0.942 ± 0.022 | — |
| x, y, z rotado (60) | 0.931 ± 0.035 | 5 de 6 |
| x, y sin rotar (40) | 0.941 ± 0.018 | 4 de 6, por muy poco |
| x, y rotado (40) | 0.930 ± 0.033 | 5 de 6 |

Rotar la palma hacia arriba empeora casi siempre, y en el pliegue difícil (participantes 6, 8 y 17)
cae 0.046: la orientación de la mano lleva información. z no aporta ni estorba de forma clara.
Nos quedamos con x, y, z sin rotar.

### Tres preguntas (contestar sin ver el código)

1. ¿Por qué el F1 de la configuración elegida en E2 no sirve como estimación final, y qué número sí?
2. Con μ = 1e-3 la brecha baja a menos de la mitad, pero el F1 empeora. ¿Cómo se explica con
   «sesgo contra varianza»?
3. ¿Qué letras de la LSM esperarías que se confundan si se quita la orientación al rotar? Comprobarlo
   en la matriz de confusión es una tarea pendiente.

---

## Respuestas de repaso de los hitos 1–3 · Bernardo (`Berny-mk`)

Preparadas con apoyo del asistente el 2026-11-27 y contrastadas con el código y los resultados
guardados. Son una guía para estudiar; queda que Bernardo las explique sin consultar el código.

### Hito 1

1. **Filas, columnas y gradiente cero.** `W(2)` tiene forma 2 × 3: cada fila corresponde a una
   neurona de destino de la capa 2 y cada columna a una neurona de origen de la capa 1.
   `W(2)[i,j]` conecta la neurona j de la primera capa con la i de la segunda. En el ejemplo,
   la segunda neurona de la capa 1 recibe z = −0.2: ReLU y su derivada valen cero allí.
   Por eso su delta es cero y toda la fila 2 de `∇W(1) ℓ` es cero. Esto se refiere al gradiente
   de los datos; un castigo sobre los pesos sí puede modificar esa fila.
2. **El error relativo de 1/3.** Si se omite el factor 2 de la pérdida cuadrática, el gradiente
   analítico queda en la mitad del correcto. La retropropagación propaga ese mismo factor a
   todas las capas. Para un bloque con gradiente no nulo g, la comprobación da
   `‖g/2 − g‖ / (‖g/2‖ + ‖g‖) = 1/3`. Un bloque completamente nulo da cero, no 1/3.
   La conclusión supone que se compara la pérdida sin un término de regularización adicional.
3. **Ridge y lasso.** Considerando solo el castigo, con w = 0.7, η = 0.1 y μ = 0.01:
   ridge resta `η·2μw = 0.0014` y deja 0.6986; lasso resta `η·μ·sign(w) = 0.001` y deja 0.699.
   Ridge reduce proporcionalmente al tamaño del peso; lasso tiene una esquina en cero y puede
   producir soluciones óptimas dispersas. Sin embargo, `optimizador.paso` usa subgradiente
   ordinario: cerca de cero puede cruzarlo y oscilar sin quedarse exactamente ahí. Un paso
   proximal con umbral suave sí pone en cero los pesos dentro del umbral. No está implementado.

Referencias: `tests/test_hilo_curso.py`, `src/redneuronal/gradcheck.py`,
`src/redneuronal/perdida.py` y `src/redneuronal/optimizador.py`.

### Hito 2

1. **Separar por participante.** Fotos de una misma persona comparten anatomía, condiciones de
   captura y, a veces, cuadros casi iguales de una grabación. Repartirlas al azar entre
   entrenamiento y evaluación mediría reconocimiento de condiciones ya vistas y podría inflar
   exactitud, F1 y MCC al presentarlos como rendimiento con personas nuevas. Separar por persona
   evalúa mejor ese objetivo y evita compartir participantes entre conjuntos.
2. **Qué le falta a la regresión logística.** Con una sola capa, los logits son funciones afines
   de los 60 números; las fronteras entre clases son lineales. Las capas ocultas con ReLU
   permiten combinar las features de forma no lineal. En E1, el F1 macro medio pasa de unos
   0.870 en logística a 0.932 en la red. Esto sugiere que las features usadas no se separan
   suficientemente bien con las fronteras lineales aprendidas; no demuestra que cualquier
   entrenamiento lineal sea incapaz de mejorar ni que haga falta una arquitectura concreta.
3. **Mayoritaria y F1 macro.** Predecir siempre la misma letra acierta aproximadamente su
   frecuencia, 0.049. Pero el F1 de las otras 20 clases es cero. Si p es la frecuencia de la
   clase predicha, su precisión es p y su exhaustividad es 1; su F1 es `2p/(1+p)`.
   Al promediar entre 21 clases, `F1 macro = 2p / (21·(1+p))`, aproximadamente 0.004.
   F1 macro da el mismo peso a cada letra y revela que el clasificador ignora casi todas.

Referencia de las métricas: `resultados/e1_baselines.json`.

### Hito 3

1. **Selección y evaluación final.** La configuración y la época ganadoras de E2 se escogieron
   mirando los mismos pliegues cuyo F1 se reporta. Escoger el máximo también selecciona ruido
   favorable, así que 0.942 es un resultado de selección, no una estimación final independiente.
   Para letras, corresponde congelar el procedimiento, entrenar con la partición de
   entrenamiento y medir una vez en la prueba oficial de D1 (participantes 18 y 20).
   El resultado final aún está pendiente; no debe confundirse con la prueba de palabras de
   UAEMex, que reserva a las personas 10 y 11.
2. **Sesgo y varianza.** Un ridge más fuerte restringe el ajuste y puede reducir varianza,
   pero aumenta el sesgo. Con μ = 1e-3 también empeora la pérdida de entrenamiento: parte de
   la reducción de la brecha se obtiene empeorando el entrenamiento, no mejorando validación.
   Una brecha pequeña no basta para elegir el modelo; hay que mirar el rendimiento absoluto
   en validación. Los resultados son compatibles con subajuste por castigo excesivo, sin que
   estas cifras constituyan por sí solas una descomposición medida de sesgo y varianza.
3. **Confusiones al quitar orientación.** La hipótesis es que se confundan letras cuya forma
   de la mano sea parecida y cuya diferencia relevante sea la orientación que se normaliza.
   No hay un par concreto de letras demostrado por los resúmenes de E3: contienen métricas
   agregadas, no matrices de confusión. Para identificarlo hay que comparar las matrices de
   las variantes con y sin rotación en los mismos pliegues de validación y comprobar los pares
   con una referencia fiable de LSM. Esa comprobación queda pendiente y no requiere abrir
   la prueba final.

Referencias: `resultados/e2_ajuste.json`, `resultados/e3_ablaciones.json` y `src/lsm/datos.py`.

---

## Hito 4 · Adaptación a la persona (2026-11-22)

### Qué hicimos

- `adaptar.py`: reentrena solo W(L) y b(L) con pocos ejemplos de una persona; las capas ocultas
  quedan fijas. Hiperparámetros fijados antes de ver resultados: lote completo, η = 0.05, 100 pasos.
- Revisamos los códigos de grabación de D1: para una misma persona y letra, los 5 códigos tienen
  distinto número de cuadros y posición, y la distancia entre códigos es de 3 a 40 veces la de dentro
  de un código. Los tratamos como grabaciones distintas (no está confirmado por el autor).
- E8 (`resultados/e8_adaptacion.json`): para cada participante de validación, se adapta con k fotos
  por letra de **una** grabación y se evalúa con sus **otras 4**, para no evaluar con cuadros vecinos.

### Resultados de E8 (F1 macro, media ± desviación sobre los 18 participantes)

| k por letra | F1 macro | participantes que mejoran | peor participante |
|---|---|---|---|
| 0 (red base) | 0.939 ± 0.037 | — | 0.824 |
| 1 | 0.939 ± 0.032 | 6 de 18 | 0.843 |
| 2 | 0.940 ± 0.031 | 5 de 18 | 0.854 |
| 5 | 0.942 ± 0.031 | 8 de 18 | 0.857 |
| 10 | 0.943 ± 0.030 | 10 de 18 | 0.862 |
| 20 | 0.944 ± 0.030 | 10 de 18 | 0.863 |

En promedio la mejora es mínima (+0.005 con k = 20). Pero ayuda justo donde la red falla: el
participante 8 pasa de 0.824 a 0.863 y el 6 de 0.939 a 0.967; los que ya estaban arriba de 0.95
quedan igual o bajan un poco. En D1 todas las fotos vienen del mismo montaje de cámara, así que el
cambio entre personas es chico; con una webcam distinta el cambio debería ser mayor, y eso se medirá
con clips propios (E6). Probar más pasos o adaptar más capas exige elegirlos sin ver estos mismos
participantes.

### Tres preguntas (contestar sin ver el código)

1. ¿Por qué evaluar con fotos de la misma grabación que se usó para adaptar inflaría el resultado?
2. Si las capas ocultas quedan fijas, ¿por qué adaptar la última capa es un problema convexo y
   reentrenar toda la red no?
3. ¿Por qué la adaptación puede empeorar a alguien que ya estaba en 0.97?

## Hito 5 · De letras a palabras: la GRU (2026-11-24)

### Por qué una red recurrente

Una letra estática es una foto: un vector x de 60 números alcanza. Una palabra es un
movimiento: una secuencia x_1, …, x_T con T = 16 momentos de 126 números cada uno. Hay dos
formas de pasársela a una red:
- **Aplanarla** (16 · 126 = 2016 entradas) y usar la red densa de la unidad 10. Es la línea
  base `mlp` de P1.
- **Una celda recurrente** que lee un momento a la vez y lleva un estado h_t que resume lo visto
  hasta t. Comparte los mismos pesos en todos los momentos, así que tiene muchos menos
  parámetros que la red aplanada.

### La celda (src/redneuronal/recurrente.py)

    z_t = σ(W_z x_t + U_z h_{t−1} + b_z)            ¿cuánto actualizo? (0 = conservo h_{t−1})
    r_t = σ(W_r x_t + U_r h_{t−1} + b_r)            ¿cuánto del pasado uso para el candidato?
    h̃_t = tanh(W_h x_t + U_h (r_t ⊙ h_{t−1}) + b_h)
    h_t = (1 − z_t) ⊙ h_{t−1} + z_t ⊙ h̃_t
    ŷ  = softmax(V [h_T; h̄] + c),   h̄ = (1/T) Σ h_t

### Retropropagación en el tiempo (BPTT)

Es la misma regla de la cadena de la unidad 10. Se «desenrolla» la red en T capas que comparten
pesos y se suman los gradientes de todas.
1. **Salida:** δ = ŷ − y (softmax con entropía cruzada, como en las letras). Entonces
   ∇V = δ [h_T; h̄]ᵀ y ∇c = δ.
2. **Lo que llega a los estados:** a h_T le llega Vᵀδ por la parte de h_T. A cada h_t le llega
   además (1/T) de la parte de h̄.
3. **Hacia atrás**, con dh = ∂L/∂h_t, para t = T, …, 1:
   - dz = dh ⊙ (h̃_t − h_{t−1})
   - dh̃ = dh ⊙ z_t
   - da_h = dh̃ ⊙ (1 − h̃_t²), porque tanh' = 1 − tanh²
   - dr = (U_hᵀ da_h) ⊙ h_{t−1}
   - da_z = dz ⊙ z_t(1 − z_t) y da_r = dr ⊙ r_t(1 − r_t), porque σ' = σ(1 − σ)
   - ∇W_g += da_g x_tᵀ, ∇U_g += da_g (entrada de U_g)ᵀ, ∇b_g += da_g, con g ∈ {z, r, h}
   - ∂L/∂h_{t−1} = dh ⊙ (1 − z_t) + (U_hᵀ da_h) ⊙ r_t + U_zᵀ da_z + U_rᵀ da_r, más su parte de h̄
4. **Comprobación:** `tests/test_recurrente.py` compara cada parámetro contra diferencias finitas
   (error < 1e-6).

### Por qué Adam y recorte

Con SGD simple la GRU aprende muy lento. Adam escala cada paso por la magnitud reciente del
gradiente de cada peso. El recorte (norma ≤ 5) evita que un gradiente que «explota» en la BPTT
arruine los pesos de un solo paso.

### Tres preguntas (contestar sin ver el código)

1. Si z_t = 0 en todos los momentos, ¿qué vale h_T? ¿Qué aprende entonces la red?
2. ¿Por qué la salida usa h̄ además de h_T? Piensa en cuántos productos de matrices recorre el
   gradiente hasta llegar a x_1 en cada caso.
3. ¿Por qué adaptar solo V y c a una persona nueva es un problema convexo, y adaptar toda la GRU
   no?

## Hito 6 · Qué tan bien reconoce palabras, y por qué falla (2026-11-25)

### Qué hicimos

- P1: cinco modelos con validación dejando una persona fuera en UAEMex (249 glosas).
- P2: ablaciones de la GRU (quitar forma, posición, mano no dominante, aumento; cambiar T).
- P3: entrenar en un dataset y evaluar en el otro, en las 11 glosas compartidas.
- P5: calibración por temperatura y umbral de «no sé».
- P6: diagnóstico con división al azar (personas conocidas) para ubicar el error.
- P7: bajar el umbral de confianza de manos de MediaPipe y medir si mejora el reconocimiento.

Todos los números están en el README y en `resultados/p*.json`.

### La lección de P6: separar las causas del error

Con personas nuevas (P1, extracción de P7) la GRU acierta 0.146 en UAEMex. Hay al menos tres explicaciones
posibles y cada una pide un remedio distinto:

| Si el problema fuera… | …con personas conocidas esperaríamos | Remedio |
|---|---|---|
| generalizar a personas | acierto alto | adaptar a quien usa la página (P4) |
| pocos ejemplos por glosa | acierto alto en ITESO completo, bajo con pocos | más datos |
| la calidad de los datos | acierto bajo aun con personas conocidas | otros datos o mejor extracción |

Resultado con la extracción de P7 (`resultados/p6_personas_conocidas.json`): UAEMex 0.121 con personas conocidas;
ITESO 0.974, y 0.876 con solo 7 ejemplos por glosa. Lo que más pesa en UAEMex es la calidad de los datos (MediaPipe no
ve mano en el 27 % de los cuadros), aunque P6 no separa del todo el número de glosas (249 contra
42) ni que en ITESO la misma persona repite cada seña.

Moraleja: antes de cambiar la red, mide dónde está el error. Un 10 % podía leerse como «la GRU es
mala»; P6 muestra que con datos de ITESO y personas conocidas la GRU llega a 97.4 %.

### P7: atacar la causa que P6 señaló

Si el problema es que MediaPipe pierde la mano, el remedio está en la extracción, no en la red.
Bajamos el umbral de confianza de manos de 0.3 a 0.1, elegido viendo solo la detección (400 fotos
al azar y una revisión a ojo de las manos nuevas), no la exactitud. Cuadros sin mano: de 26.9 % a
15.1 %. La GRU sube de 0.107 a 0.146 con personas nuevas y mejoran 8 de 9 personas (Wilcoxon
p = 0.008). Con la extracción nueva se volvieron a correr P1–P6; los números del README son ésos.

Dos detalles de método que conviene saber explicar:
- La comparación es pareada: la misma persona evaluada con las dos extracciones. Con 9 personas
  la prueba de signos solo puede dar p ≥ 0.004 (9 de 9); por eso también se reporta Wilcoxon.
- Al rehacer P5 su criterio eligió un umbral que respondía al 0.7 % de las señas (14 de 15 bien).
  Un criterio de «exactitud ≥ 90 %» sin cobertura mínima premia responder casi nada; ahora exige
  responder al menos al 20 %.

### Tres preguntas (contestar sin ver el código)

1. ¿Por qué P6 no sirve como resultado de generalización, y aun así sirve para algo?
2. En P2, quitar la forma de la mano baja de 0.146 a 0.052 y quitar la posición solo a 0.126.
   ¿Qué te dice eso sobre qué información usa la GRU?
3. P5 da AUROC 0.566 entre señas conocidas y desconocidas. ¿Qué significa un AUROC de 0.5 y por
   qué la temperatura no lo mejora?
4. ¿Por qué el umbral de P7 se eligió con la tasa de detección y no con la exactitud de P1?

## Hito 7 · Casi el doble de acierto sin cambiar los datos (2026-11-28)

### Qué hicimos

P8 (`resultados/p8_mejoras.json`): con la misma validación, las mismas particiones y las mismas
semillas que P1, probamos cambios uno por uno y los combinamos. Cada modelo se entrena una vez
por pliegue y se guardan sus probabilidades; un ensamble es un promedio de ellas, así que todas
las comparaciones son pareadas por persona (Wilcoxon, como en P7). La regla para adoptar un
cambio se fijó antes: Wilcoxon p < 0.05 contra la variante de la que sale.

| Variante (top-1, media ± desviación en 9 personas) | Resultado |
|---|---|
| GRU de P1 (línea base) | 0.146 ± 0.048 |
| 3 semillas promediadas | 0.175 ± 0.055 |
| + geometría de la mano | 0.210 ± 0.072 |
| + apagar 15 % de cuadros de mano al entrenar | 0.230 ± 0.072 |
| + cabeza lineal (mitad y mitad) | 0.253 ± 0.084 |
| 6 GRU (3 al revés) + cabeza lineal con aumento: **modelo P8** | **0.276 ± 0.090** (top-5 0.493; mejoran las 9 personas) |

Probado y descartado (una semilla, contra la GRU con geometría y cuadros apagados, 0.183):
100 épocas 0.183, aumento el doble de fuerte 0.190, apagar 30 % 0.194; ninguno con p < 0.05.
Apagar 15 % sí pasó la regla con una semilla (0.161 → 0.183, p = 0.008); en el paso con 3
semillas de la tabla (0.210 → 0.230) la prueba da p = 0.074.

### Por qué funciona cada pieza

- **Geometría de la mano.** Para cada dedo, el ángulo en sus tres articulaciones,
  θ = arccos(u·v / ‖u‖‖v‖), con u y v los huesos que llegan a la articulación; más las distancias
  entre puntas y de cada punta a la muñeca. Un ángulo no cambia si la mano gira o se ve más
  grande: justo lo que cambia de una persona a otra. La red podría aprender esa función de los
  60 números de la forma, pero con ~8 ejemplos por glosa no le alcanza; dársela hecha es un
  sesgo inductivo útil. Se calcula dentro del modelo, después del aumento, para que siga a la
  mano aumentada.
- **Apagar cuadros.** En UAEMex MediaPipe no ve ninguna mano en el 15.1 % de los cuadros (P7), y
  muchos más en que falta solo una. Si al entrenar se borra una mano al azar (15 % de los cuadros), la red
  aprende a no depender de un cuadro en particular: es el mismo fallo que verá al evaluar.
- **Ensambles.** Promediar modelos que se equivocan en cosas distintas baja la varianza del
  error. Una sola GRU cambia con la semilla (P8: 0.146, 0.130 y 0.142); el promedio de las
  tres, 0.175, es mejor que cualquiera.
- **La cabeza lineal.** Una regresión ridge, W = (AᵀA + λI)⁻¹AᵀY en forma cerrada, sobre un
  resumen de la seña completa: media, desviación, mínimo y máximo de cada columna en el tiempo,
  más la media de cada mitad y de cada tercio (sin esos tramos no sabe qué pasa primero: 0.145;
  con ellos, 0.176, igual que la GRU sola). Como resume, no le afectan los cuadros perdidos ni
  la velocidad de la seña, y por eso se equivoca distinto que la GRU.

### El ensamble es una sola capa softmax

log softmax(z) = z − log Σ e^z, y el segundo término es el mismo para todas las clases. Así,
softmax(Σ wᵢ log Pᵢ) = softmax(Σ wᵢ zᵢ): promediar logaritmos de probabilidades es lo mismo que
sumar los logits con pesos. Por eso la página corre el ensamble como una sola capa
ŷ = softmax(V r + c), con r = los resúmenes [h_T; h̄] de las 6 GRU seguidos del resumen
estandarizado de la cabeza lineal, y los pesos wᵢ ya multiplicados en V y c. La adaptación a la
persona (reentrenar V y c, convexo) funciona igual que antes, ahora sobre todo el ensamble.

### Lo que no adoptamos aunque subía la media

Buscar las manos que faltan en recortes donde se ven el doble de grandes baja los cuadros sin
mano de 15.1 % a 3.9 %, y el ensamble sube a 0.296. Pero solo mejoran 5 de 9 personas (p = 0.16).
La regla de P8 dice que no; las manos nuevas pueden incluir detecciones falsas.
Después, P9 sí adoptó las extracciones múltiples, y `web/camara.js` busca en seis recortes
cuando falta una mano cuya muñeca se ve. Leer las fotos
como video (seguimiento de MediaPipe) no recuperó manos (16.1 % → 16.5 % sin mano, tamiz de
`resultados/p8_tamiz.json`).

### Tres preguntas (contestar sin ver el código)

1. ¿Por qué un ángulo entre huesos no cambia si la mano gira o se acerca a la cámara, y por qué
   eso ayuda con personas nuevas?
2. Demuestra que softmax(Σ wᵢ log softmax(zᵢ)) = softmax(Σ wᵢ zᵢ). ¿Qué permite eso en la página?
3. Los tramos de la cabeza lineal se eligieron mirando esta misma validación. ¿Por qué eso hace
   el 0.276 algo optimista, y qué número lo confirmaría sin trampa?

Nota histórica: P8 fue reemplazado por P9 como modelo de la página. El resultado vigente de P5
con ese ensamble está en `resultados/p5_no_se_pagina.json`: top-1 0.350 en UAEMex de personas
nuevas y ECE 0.052 sin calibrar.

## Hito 8 · Elegir sin hacer trampa: tres familias de mejoras y una confirmación (2026-11-29)

### El protocolo: elegir en unas personas, confirmar en otras

Con 9 personas de validación, probar decenas de ideas y quedarse con la mejor infla el número:
parte de la ventaja de la ganadora es suerte en esas mismas personas. Por eso P9 separó:
- **Selección**: toda decisión (qué idea sirve, hiperparámetros, pesos del ensamble) se tomó
  solo con los pliegues de uaemex-01 a 06. En cada pliegue se entrena con las otras personas
  de 01–09 (07, 08 y 09 sí entrenan).
- **Confirmación**: el candidato se congeló (la receta completa, con pesos, quedó escrita en
  `resultados/p9_confirmacion.json` antes de evaluar) y se evaluó **una sola vez** en los
  pliegues uaemex-07, 08 y 09. La regla, escrita antes: se adopta si el top-1 medio sube contra
  P8 y mejoran al menos 2 de las 3 personas.
- uaemex-10 y 11 siguen sin tocarse: son la prueba final.

En 01–06 la referencia P8 da 0.309 (top-5 0.534). Tres familias se probaron por separado
(`resultados/p9_datos.json`, `p9_aumento.json`, `p9_arquitectura.json`):

| Familia | Lo que ganó (en 01–06) | top-1 | contra P8 |
|---|---|---|---|
| datos | entrenar con 3 extracciones de las mismas fotos y promediar las 3 al probar | 0.377 | 6 de 6 mejoran, p = 0.031 |
| aumento | paso coseno + reemplazo + abandono del resumen en las GRU (peso 0.7) | 0.333 | 5 de 6, p = 0.062 |
| arquitectura | 3 TCN con abandono y SWA agregadas a P8 (tercios) | 0.328 | 6 de 6, p = 0.031 |

Con n = 6, p = 0.031 es lo mínimo que puede dar Wilcoxon (las 6 a favor): muchas variantes lo
alcanzan, así que esa p sola no separa a las buenas de las afortunadas.

### La combinación (`resultados/p9_confirmacion.json`)

Regla escrita antes de ver las combinaciones: la base es la familia datos; una variante que le
agrega otra familia la reemplaza solo si sube al menos 0.005 de top-1 medio y mejoran al menos
4 de 6 personas; y probar con las 3 extracciones (que obliga a buscar manos en recortes en la
cámara) se queda solo si gana por al menos 0.01 a probar con la normal.

| Variante (pliegues 01–06) | top-1 | top-5 |
|---|---|---|
| P8 | 0.309 | 0.534 |
| datos (P8 con 3 extracciones) | 0.377 | 0.625 |
| datos + GRU de la familia aumento, 0.5/0.5 | 0.376 | 0.639 |
| datos + 12 GRU (las de P8 y las de aumento) | 0.389 | 0.637 |
| datos + TCN, tercios | 0.392 | 0.660 |
| datos + GRU de aumento, 0.7/0.3 | 0.399 | 0.645 |
| **datos + GRU de aumento + TCN, tercios** | **0.405** | **0.653** |
| la misma, probada solo con la extracción normal | 0.361 | 0.610 |

La elegida supera a la base datos por +0.029 (mejoran 5 de 6) y a su versión probada solo con
la normal por +0.044, así que pasó las dos reglas.

**Confirmación (07–09, una sola vez):** P8 0.211 → candidato **0.309** (+0.098; top-5 0.412 →
0.554); mejoran las 3 personas (07: 0.083 → 0.150; 08: 0.303 → 0.426; 09: 0.247 → 0.352). Con 3
personas Wilcoxon no puede bajar de p = 0.25: la confirmación dice «mejora en las tres», no
«significativo». En las 9 personas, P8 0.276 → 0.373 y mejoran las 9 (p = 0.004), pero ese
número incluye los pliegues con que se eligió y es optimista. La mejora en 07–09 (+0.098) es del
mismo tamaño que en 01–06 (+0.097): con solo 3 personas no prueba que no haya inflación por la
selección, pero tampoco la sugiere.

### Por qué funciona cada pieza

- **Varias extracciones de las mismas fotos.** La extracción normal, la que además busca en
  recortes las manos que faltan (cuadros sin mano: 15.1 % → 3.9 %) y una «filtrada» (la normal
  más solo las manos de recortes con palma de tamaño plausible) son tres mediciones ruidosas de
  la misma seña. Entrenar con las tres es aumento de datos con ruido real de medición (no
  inventado); promediar las tres al probar baja la varianza del error de MediaPipe, igual que
  promediar modelos baja la del error del modelo. Para no entrenar más, las GRU van 20 épocas:
  con 3 copias de cada seña son los mismos pasos que 60.
- **Aumento por reemplazo.** Con ~8 ejemplos por glosa la red ve pocas combinaciones de «mano
  dominante de una persona» con «mano no dominante de otra». Reemplazar la mano no dominante,
  o el final de la seña, por el de otra persona en la misma glosa crea combinaciones nuevas
  que siguen siendo esa glosa.
- **Abandono (dropout) invertido del resumen.** Al entrenar, cada número de r = [h_T; h̄] se
  apaga con probabilidad p y los que quedan se multiplican por 1/(1 − p). Así E[r̃] = r: al
  predecir no se apaga nada y no hay que reescalar. La capa de salida no puede depender de unas
  pocas neuronas, que es otra forma de regularizar. En la BPTT solo cambia el inicio: si
  r̃ = m ⊙ r, entonces ∂L/∂r = m ⊙ (Vᵀδ) y ∇V = δ r̃ᵀ (recurrente.gradiente, con prueba de
  diferencias finitas).
- **Paso coseno.** η baja de 2e-3 a 2e-3 · 0.02 con medio coseno: pasos grandes al principio,
  finos al final.
- **TCN.** Cada capa mira tres momentos (t − dil, t, t + dil) con dilataciones 1, 2 y 4, así
  que la última ve 15 de los 16 momentos sin recurrencia. El resumen [media; máximo] es
  insensible a cuándo pasa algo; el máximo pasa el gradiente solo por el momento que lo
  alcanzó (es la regla de la cadena de max: derivada 1 en el argmax, 0 en los demás). Se
  equivoca distinto que la GRU, y por eso suma al ensamble.
- **SWA.** Los pesos finales de cada TCN son el promedio de los del final de sus últimas
  épocas (las 14–19 de 20): un punto más «plano» del error, que cambia menos con la persona.

### Promediar extracciones también es una sola capa

Con zₑ = V rₑ + c los logits en la extracción e, Python promedia log softmax(zₑ), que es
zₑ − (una constante por seña); así softmax(media de log Pₑ) = softmax(media de zₑ) =
softmax(V · (media de rₑ) + c). La página calcula r en cada extracción, promedia y aplica la
misma capa de salida; la adaptación a la persona reentrena V y c sobre ese r promedio.

### Tres preguntas (contestar sin ver el código)

1. ¿Por qué la p de Wilcoxon de la confirmación (0.25) no puede ser menor con 3 personas, y
   qué agrega entonces la confirmación si no da significancia?
2. Con dropout invertido, ¿por qué no hay que multiplicar por (1 − p) al predecir? Escribe
   E[r̃] para un número del resumen.
3. Si en vivo la cámara ve casi siempre las dos manos, ¿qué pasa con el promedio de las 3
   extracciones? ¿Se pierde la mejora del entrenamiento con 3 extracciones?

Nota: con ITESO en el entrenamiento (el modelo de la página; `resultados/p5_no_se_pagina.json`,
rehecho con P9) acierta 0.350 de las señas de UAEMex de personas nuevas.
Su ECE sin calibrar ya es 0.052; con la temperatura elegida en validación queda en 0.063, así que
calibrar casi no aporta. El umbral operativo 0.30 se eligió viendo los mismos datos de
01–09 usados durante el desarrollo: su cobertura y exactitud son exploratorias.
En vivo la página solo busca en recortes cuando falta una mano cuya
muñeca se ve (en UAEMex se buscaba en toda foto con menos de dos manos): en reposo las manos
quedan fuera de cuadro y buscar ahí costaría 6 detecciones por cuadro sin nada que hallar.

## N8 · Qué señas confunde el modelo (2026-12-04)

`src/lsm/palabras/analizar_errores.py` → `resultados/errores_por_glosa.json`. No entrena nada:
junta las probabilidades que P9 ya guardó por persona (cada una de un modelo que no vio a esa
persona) con los pesos del candidato congelado, que es la receta de la página. La media por
persona da exactamente la de la confirmación de P9 (0.309 en 07–09, 0.373 en 01–09). Por glosa
se usan los 9 pliegues, porque 07–09 solos dan unas 3 señas por glosa.

**Lo que salió.** De 249 glosas, 30 no se aciertan nunca y ninguna siempre (la mejor, 8 de 9).
La dificultad de cada glosa se repite en parte entre grupos de personas: el acierto por glosa de
01–06 y el de 07–09 se correlacionan (Spearman 0.45, p = 5e-14). Pero quién hace la seña también
pesa mucho: con la misma receta, la persona 07 acierta 0.15 y la 05, 0.47.

**En qué se parecen los pares que confunde.** Una seña se describe con unos cuantos parámetros:
la forma de la mano, su orientación, el lugar y el movimiento. Para cada glosa se midió cada uno
en los puntos de UAEMex, más cuántas veces se ve la otra mano:
- la **forma** sin importar cómo está girada la mano (los 30 números de geometría: flexión de
  cada dedo y distancias entre puntas);
- la **orientación**: hacia dónde apuntan los dedos y la palma;
- el **lugar** medio de la muñeca respecto a los hombros;
- el **movimiento**: el recorrido de la muñeca sin su lugar medio.

Cada par de glosas recibe un percentil por componente: 0 es el par más parecido del vocabulario y
0.5 es como uno al azar. En los ~31 mil pares, los 164 que el modelo confunde dos veces o más se
parecen más que los que nunca confunde, en las cinco componentes. La medida es el AUC: la
probabilidad de que un par confundido sea más parecido que uno no confundido.

| Componente | AUC |
|---|---|
| Orientación | 0.75 |
| Forma | 0.75 |
| Lugar | 0.65 |
| Cuántas manos se ven | 0.64 |
| Movimiento | 0.61 |

Los pares comparten glosas y no son independientes, así que se probó revolviendo las glosas. En
1000 revueltas, el 95 % de los AUC al azar quedó abajo de 0.54 y ninguno llegó a los medidos
(p ≤ 0.001). Es una asociación, no una prueba de qué usa la red por dentro. Pero es coherente con
su entrada: de los 63 números de cada mano, 60 son sus puntos sin girar (llevan forma y orientación
juntas) y solo 2 el lugar, y todos los miembros del ensamble agregan los 30 de geometría. Ejemplos
(percentiles en el orden forma, orientación, lugar, movimiento):
- **MAMÁ ↔ MUDO** se parecen en todo: 0.03, 0.15, 0.15, 0.02, y también en cuántas manos se ven (0.01).
- **AUTOBÚS ↔ ESCUCHAR**: 0.04, 0.04, 0.17, 0.00.
- **VASO ↔ VIDRIO** (6 errores): 0.17, 0.05, 0.01, 0.10.
- **NOVIA ↔ SÁBADO**, el par más confundido (7 errores), se parece sobre todo en orientación (0.01)
  y movimiento (0.06). En la forma de los dedos se parece menos (0.23).
- **ELLA ↔ ELLAS**, la misma palabra en singular y plural, tienen la misma forma de mano (0.01),
  aunque en promedio cambian de lugar (0.80).

No todo se explica así. HERMANA ↔ HERMANO solo se parecen en orientación (0.11), y estas medias
de toda la seña no dicen por qué se confunden.

**En qué se fija la red.** `src/lsm/palabras/importancia_entradas.py` →
`resultados/importancia_entradas.json`. Usa los modelos que no vieron a 07, 08 o 09 (los de la
simulación en vivo). A cada seña se le cambia **una parte** de la entrada por la de otra seña al
azar, en las dos manos y en las 3 extracciones, y se mide cuánto baja el top-1. Son 5 repeticiones
y el top-1 normal es 0.31 en promedio:

| Parte cambiada | Top-1 |
|---|---|
| Todo (control) | 0.00 |
| La otra mano | 0.09 |
| Orientación | 0.10 |
| Forma | 0.12 |
| Lugar y movimiento juntos | 0.22 |
| Lugar | 0.24 |
| Movimiento | 0.30 |

La red se apoya sobre todo en las manos mismas, y casi nada en el movimiento de la muñeca: lo
mismo que sugerían los pares confundidos. Las caídas son un piso, porque solo se cambian los
cuadros donde se ve la mano en las dos señas.

Con `--pagina` se mide igual el modelo publicado (`resultados/importancia_entradas_pagina.json`).
Ese modelo entrenó también con los videos de ITESO, y se prueba en el dataset propio de webcam,
que nunca vio y donde el movimiento sí se ve (30 cuadros por segundo). Eligiendo solo entre las
glosas que grabó cada persona:

| Parte cambiada | p1 | p2 |
|---|---|---|
| Nada | 0.39 | 0.43 |
| Movimiento | 0.39 | 0.42 |
| Lugar | 0.39 | 0.42 |
| Otra mano | 0.30 | 0.39 |
| Orientación | 0.34 | 0.31 |
| Forma | 0.21 | 0.15 |

Tampoco usa el movimiento: reconoce casi solo por la forma de la mano. Una razón probable está
en los datos. La mayor parte del entrenamiento son las 249 glosas de UAEMex, con unas 13 fotos
por seña (de 5 a 33), y el lugar depende de dónde se para cada persona. Con eso el recorrido de
la muñeca es poco confiable, y a la red le basta la forma para la mayoría de las señas. Lo que
sigue está en N15 (REPARTO).

**La cara no se ve.** Las 12 glosas que nombran una parte de la cabeza o de la cara (BOCA, OJOS,
NARIZ, OREJAS…) se aciertan en promedio 0.08, contra 0.39 del resto (Mann-Whitney p = 2e-5). Esa
lista se armó después de ver la tabla, así que es exploratorio. La explicación probable es que
esas señas se distinguen por qué parte de la cara toca o señala la mano, y la red no recibe ningún
punto de la cara: el lugar entra solo como la muñeca respecto al centro de los hombros. Una
feature con la punta del índice respecto a la nariz podría ayudar, pero habría que probarla con el
protocolo de P9.

**Errores del dataset.** Revisando las fotos de las personas 01–09 (la 10 y la 11 no se miran):
- **8 pares de señas con todas sus fotos idénticas byte por byte y glosas distintas.** Cinco son de
  la persona 01: HERMANA/HERMANO, JOVEN/NIÑO, MUDO/FUERTE, SAL/QUIERO-MÁS y
  OLVIDAR/BAJA-CALIFORNIA. Las otras tres son COMER/PARAR (02), CAMISA/CAMIONETA (03) y
  COMIDA/COMER (04). Ningún modelo puede acertar las dos de un par. Son 16 de 2,198 señas, entre
  ellas 2 de las 9 de COMER, que está en nuestra lista de T5.
- **OÍDO/MEJILLA de la persona 01 comparten 4 de sus 15 fotos.**
- **Dos carpetas tienen el nombre de otra clase.**
  - `228/07229` está entre las de DURANGO, pero su nombre dice GUANAJUATO. La persona 07 no tiene
    otra GUANAJUATO, y el modelo pone GUANAJUATO en el lugar 6 de 249 y DURANGO en el 121: todo
    indica que es una GUANAJUATO mal guardada.
  - `249/08248` está entre las de ZACATECAS con nombre de YUCATÁN. No comparte fotos con la
    `248/08248`, así que parece solo un nombre mal puesto.

Varias son palabras que no tienen por qué parecerse, así que lo más probable es que se copiaron o
guardaron mal al armar el dataset.

### Dos preguntas (contestar sin ver el código)

1. ¿Por qué el AUC de los ~31 mil pares respalda más la idea de «confunde lo que se parece» que
   mirar solo los 20 pares más confundidos? (Pista: con 5 componentes, ¿qué tan seguido un par al
   azar queda abajo del percentil 0.25 en al menos una?)
2. Si dos señas tienen las mismas fotos y etiquetas distintas, ¿qué le pasa a la pérdida de
   entrenamiento en esas dos señas, por mucho que entrenes?

## Hito 9 · Del clip a la cámara continua (2026-12-03)

### Qué hicimos y qué significa

`resultados/simulacion_vivo.json` distingue dos modos con fotos de UAEMex 07–09 y Chrome
sin interfaz. Con cortes exactos y puntos extraídos, el modelo JavaScript alcanza top-1
0.309. Al dejar que el segmentador encuentre los cortes, el modo «cuadros» da 0.193 y
el modo que simula una cámara de 15 fotos/s da 0.120. Las personas 07–09 ya participaron
en P9; estas cifras diagnostican la tubería, no son evaluación final ni webcam física.

B6 usa `resultados/diagnostico_cortes.json`: seleccionó parámetros con 01–04 y comprobó
sin reajuste en 05–06. Con la regla nueva, el costo de omisiones + fragmentaciones +
2 × fusiones bajó de 180 a 154 en selección y de 105 a 88 en comprobación; en 05–06
las fusiones bajaron de 8 a 6. La regla está en `web/segmentador.js`, pero queda medir
reconocimiento y cortes con cámara antes de cerrar B6. Como 05–06 ya se habían usado,
la comprobación es exploratoria.

El umbral 0.30 de «no sé» se publicó el 2 de diciembre en `modelos/palabras.json`.
`resultados/p5_no_se_pagina.json` registra su curva; la elección usó personas 01–09,
por lo que falta medir cobertura y exactitud entre respuestas en sesiones nuevas de N4.
La misma fecha se añadió aviso de hombros fuera de cuadro a la página y al grabador,
se filtraron manos falsas lejos de los brazos y se mejoró el encuadre y movimiento del
avatar. Ninguno de esos cambios reemplaza la evaluación humana pendiente.

### Tres preguntas (contestar sin ver el código)

1. ¿Por qué 0.309 con cortes exactos puede bajar a 0.193 cuando hay que segmentar?
2. ¿Qué demuestran las cifras de B6 sobre puntos extraídos, y qué prueba con cámara falta?
3. ¿Por qué el umbral 0.30 necesita sesiones nuevas antes de afirmar su cobertura real?

## P13 · ¿Darle a la red el lugar y el movimiento ya calculados? (N15, 2026-12-05)

`src/lsm/palabras/experimentos/p13_lugar_movimiento.py` → `resultados/p13_lugar_movimiento.json`.
Las reglas se fijaron antes de entrenar. Hubo una corrección, también antes de ver resultados: la
prueba de webcam cuenta celdas persona × glosa y no señas sueltas, porque las 10 repeticiones de
una glosa, grabadas seguidas, se parecen tanto que son casi una sola prueba.

Se probaron dos ideas:
- **A:** la red recibe la nariz y, por mano, la muñeca respecto a la nariz y su velocidad.
- **B:** al entrenar se tapa la forma de la mano en el 25 % de las señas.

Para decidir, cada variante se entrenó con UAEMex e ITESO y se probó en las grabaciones de webcam
(p1 y p2), con UAEMex 01–06 como guarda.

| | Webcam | Celdas mejor / peor | UAEMex 01–06 | Caída al revolver el movimiento |
|---|---|---|---|---|
| Receta actual | 0.208 | | 0.405 | 0.00 |
| A | 0.228 (p1 −0.007, p2 +0.052) | 9 / 2 (p = 0.36) | 0.378 | 0.00 |
| B | 0.220 (p1 −0.004, p2 +0.030) | 6 / 5 (p = 0.66) | 0.386 | 0.00 |

**Ninguna pasa.** Las dos empeoran UAEMex y la red sigue sin usar el movimiento. La receta actual
entrenada aquí elige lo mismo que el modelo publicado en el 97.8 % de las señas, así que la
comparación es justa.

Una explicación probable sale de N8. En UAEMex, que es la mayor parte del entrenamiento, cada seña
son unas 13 fotos y MediaPipe ve el cuerpo en ~30 % de ellas: ni la nariz ni el recorrido de la
muñeca son confiables ahí. Darle esos números ya calculados no inventa la información que falta.
Lo que falta es video con movimiento real de muchas personas, como el CICESE o las sesiones de T5.

Pregunta: si una idea sube la webcam 2 puntos pero solo para una de las dos personas, ¿por qué no
basta para adoptarla?

## P14 · ¿Entrenar también con el CICESE? (N16, 2026-12-06)

`src/lsm/palabras/experimentos/p14_cicese.py` → `resultados/p14_cicese.json`. El CICESE trae video de 12 personas
para 19 glosas nuestras (docs/DATOS.md, P4). Los datos se repartieron antes de entrenar:
- **Validación** (decide): las sesiones de T5 que p1 y p2 grabaron después de P13, 220 señas que nadie había usado.
- **Prueba final** (no se toca): la sesión de Alexis y uaemex-10/11, hasta que el modelo quede congelado.

Las reglas también se fijaron antes de entrenar, con dos correcciones hechas antes de ver resultados:
- la prueba cuenta **celdas persona × glosa**, porque las 10 repeticiones de una glosa son casi una sola prueba;
- la guarda de UAEMex tolera **0.012** y no 0.005, porque 0.005 es menos que el ruido entre dos entrenamientos de la misma
  receta. Ojo: con 0.005 el CICESE no habría pasado (bajó 0.011).

| | Validación | p1 | p2 | 5 glosas del CICESE | 6 glosas restantes | UAEMex 01–06 |
|---|---|---|---|---|---|---|
| Sin CICESE | 0.173 | | | 0.28 | 0.08 | 0.405 |
| Con CICESE | **0.427** | +0.21 | +0.30 | **0.87** | 0.06 | 0.395 |

En celdas, 9 mejoran y 3 empeoran (p = 0.010): **pasa**. La mejora casi toda está en las glosas que trae el CICESE: más
personas y video para esas palabras. En las demás no ayuda; en el dataset propio anterior baja de 0.208 a 0.186. Revolver el
movimiento sigue sin costar nada. La red usa todavía más la forma de la mano, así que el CICESE no le enseñó a usar el
movimiento: le enseñó esas palabras con más personas.

Pregunta: si la mejora está solo en las 5 glosas que trae el CICESE, ¿qué datos harían falta para mejorar las demás?

## P16 · ¿Asignar las manos por la pose? (N14, paso B, 2026-12-07)

**Pregunta.** MediaPipe a veces ve dos veces la misma mano, o la mano entra sola cerca del centro, y el
seguimiento por continuidad la pone en el brazo que no es (en el canal pasa en 9 % de las señas). La
asignación híbrida (`secuencias.ASIGNACION = "hibrida"`) deja cada mano en el brazo de la muñeca de la pose
cuando hay hombros plausibles y quita la mano puesta en el brazo ajeno. Sin reentrenar (paso A, exploratorio)
había subido el dataset propio anterior de 0.210 a 0.258.

**Protocolo** (`src/lsm/palabras/experimentos/p16_asignacion.py`, actualizado y aprobado por el equipo antes
de reentrenar): receta de hoy (UAEMex 01–09, ITESO y CICESE); continuidad es la variante «cicese» de P14
(comprobado: entradas idénticas bit por bit); decide la validación de T5 con la regla de P14 (+0.02, ninguna
persona baja, prueba por celdas p < 0.05) y guarda de UAEMex 01–06 (no bajar más de 0.012); si pasa,
confirmación una vez en 07–09. Una revisión independiente, antes de ver resultados, encontró que la mano
dominante se votaba por extracción y con la híbrida uaemex-02 entraba espejada en «recortes»; se corrigió
(`conjunto.dominancia_de_extracciones`, un solo voto por persona con las tres extracciones), se borró lo poco
entrenado y se volvió a entrenar.

**Resultado** (`resultados/p16_asignacion.json`): **no pasa; no se adopta** (no hizo falta la confirmación).

| | continuidad | híbrida |
|---|---|---|
| validación, top-1 | 0.427 | 0.455 (+0.027) |
| p1 / p2 | | +0.027 / +0.027 |
| celdas que mejoran / empeoran (de 22) | | 3 / 1, p = 0.37 |
| UAEMex 01–06 (guarda) | 0.395 | 0.374 (−0.021) |

Fallan dos condiciones: la prueba por celdas (solo 4 de 22 celdas cambian) y la guarda de UAEMex, que baja en
5 de los 6 pliegues (01 0.439→0.447, 02 0.238→0.234, 03 0.414→0.336, 04 0.388→0.376, 05 0.465→0.449,
06 0.424→0.403). Es lo que el paso A ya advertía con un modelo barato: en UAEMex la pose es mala (ropa negra,
caras pixeladas) y, aunque los hombros parezcan plausibles en 42 % de sus señas, poner las manos según esa
pose las confunde más de lo que arregla. En la webcam, donde la pose es buena, sí ayuda un poco (y en el
propio anterior 0.186 → 0.210, diagnóstico).

**Qué sigue.** La receta no cambia, así que la nueva prueba del canal que se acordó «si la N14 pasa» no se
dispara. Una idea que NO se probó (sería otra hipótesis, con su regla y de preferencia validación nueva):
usar la asignación por pose solo en los datos con buena pose (webcam, ITESO, CICESE, el canal) y dejar la
continuidad en UAEMex.

*Nota del 2026-12-09:* el canal sí se volvió a probar después, en P18, junto con las sesiones de p1 y p2, y pasó.
Desde N25 las sesiones de T5 y p5–p9 entrenan el modelo de la página, así que para esa idea ya no queda validación
limpia: haría falta grabar personas nuevas. El modelo de N25 usa la continuidad, como todos los anteriores.
Este PR también cambia cómo se vota la mano dominante (`conjunto.dominancia_de_extracciones`, un voto por persona
con las tres extracciones). Se comprobó el 2026-12-09 que con la continuidad no mueve nada: las entradas de la red
para el modelo de N25 (6680 señas × 3 extracciones, antes de quitar el corpus22) salen idénticas bit por bit con el
código de main y con el de esta rama.

## N17 · Tabla para señalar en el avatar (2026-12-06)

#### Qué hace

`web/senalar.js` le dice al avatar, por glosa, a qué parte del cuerpo llega el dedo o hacia dónde apunta el índice. Hace falta porque la profundidad de MediaPipe se inventa: en los clips el dedo que «toca» la oreja queda de 10 a 20 cm delante de la cara. Además, el índice que apunta a la cámara sale acortado y torcido: en los pronombres del canal se desvía de 70 a 100°.

La tabla **no reemplaza el clip, lo corrige**:

- El clip da el ritmo, la forma de la mano y la ida y vuelta.
- La tabla da el lugar: a dónde llega el punto de contacto, o hacia dónde apunta el índice.
- La ventana de la corrección se busca en los datos vistos de frente (x, y):
  - Al **tocar**, son los cuadros más cercanos a la parte del cuerpo.
  - Al **señalar en el aire**, es el tramo en que la muñeca se sostiene quieta del lado del lugar.
  - En un **barrido**, es el tramo en que la mano está arriba.
- Las rampas son suaves y duran lo que pidan dos topes por segundo (no por cuadro dibujado): 360 °/s de giro y 0.3 m/s de acercamiento.
- **La corrección vale 0 en el primer y el último cuadro del clip.** Así las transiciones de la página (desde el reposo, desde otra glosa o hacia una letra) salen y llegan a los cuadros de los datos, igual que sin tabla. Si las rampas no caben, la ventana se acorta (a lo más 40 %) y lo que todavía no cabe se le quita a la rampa, que entonces pasa los topes por segundo. Pasa en casi todos los clips del canal, que empiezan o terminan con la mano ya en su lugar: TU tenía la ventana en los cuadros 3 a 35 y ahora en 11 a 30.
- **La corrección se calcula una vez, en el tiempo del clip, y queda en los cuadros** (la mano girada y cuánto se mueve la muñeca, `desplazamientos`). Al dibujar solo se interpola: la muñeca se mueve antes de poner el codo, sin pasar del 98 % del alcance del brazo, y el codo usa los largos de hueso de los datos. La muñeca dibujada ya no depende de los fps de la pantalla ni de la velocidad.
- **Con peso 0 el avatar queda exactamente igual que antes.**
- La tabla solo corrige clips de un **origen con que se probó**: los cortes del canal y, uno por uno, los clips de otras fuentes que se midieron (campo `origenes` de la entrada). Con el `modelos/animaciones.json` publicado, BOCA (foto de UAEMex) y ELLA (grabación propia) no se corrigen (ver «Límites»). Desde el 2026-12-08 son solo los cortes del canal B: «canal-» también dejaba pasar los canales C y D sin medirlos. Del C se midieron sus pronombres y entran TU, EL y ELLOS (ver `docs/DATOS.md`, «Prioridad de los clips del avatar»).

| Seña | Cómo es en la tabla |
|---|---|
| OREJAS, NARIZ, BOCA | El índice toca la parte, a 1 mm. En la oreja, la mano llega por delante y desde abajo. |
| OJOS | El índice queda bajo el ojo, a 1 cm. |
| YO | El índice toca el centro del pecho y la muñeca queda afuera y abajo. |
| TU, EL | La mano gira sobre la muñeca para que el índice (p5→p8) apunte a quien está enfrente, a la altura del pecho (TU), o al frente en diagonal, del lado de la mano (EL). |
| ELLA | Dos fases: primero señala como EL y luego el índice toca la barbilla. |
| ELLOS, ELLAS | Barrido corto hacia el lado de la mano. |
| USTEDES | Barrido del frente hacia el lado de la mano. |
| NOSOTROS | El índice traza un arco sobre el pecho, de un hombro al otro. El clip (fotos de UAEMex) solo da el tiempo. La mano va con el índice hacia el pecho y no gira como en las fotos. |

En las señas con índice, si en los datos el índice sale doblado, la mano toma la forma de la letra D. En una mano izquierda (seña reflejada) la D se refleja antes de ponerla. Dentro de la ventana, la D gira para que su índice apunte como el de los datos; en los bordes del clip queda en el marco de la mano de los datos.

Al apuntar, si con la muñeca de los datos no se puede apuntar sin doblarla más de 50°, la muñeca se acerca hacia donde quedaría con el brazo apuntando. Pasa en el canal, donde la mano sale a la altura de la barbilla. Se acerca lo justo, con la misma fracción en toda la ventana.

Dentro de la ventana, la orientación de la mano la da la tabla y no cada cuadro de los datos. Así no se ven los volteos de MediaPipe.

Al calcular cada cuadro, el punto que toca se lleva a su lugar, la mano se saca de las piezas de la cabeza y del torso, la muñeca se acerca al alcance del brazo y se pone el codo con `limitarMuneca`. Lo que `limitarMuneca` gira la mano se hace a medias y sobre el punto de contacto, y se repite hasta que la punta queda en su lugar. Así la cabeza se revisa antes de poner el codo, y el codo acompaña a la muñeca.

La tabla también cambia la revisión de la cabeza (paso 2a del plan): el elipsoide único se cambió por las piezas que se dibujan (cráneo, mentón, nariz, orejas y cabello), y la cabeza se revisa otra vez al final. Las medidas de la cabeza, el torso y los dedos están en un solo lugar, `web/cuerpo.js`: `avatar.js` dibuja con ellas y `senalar.js` toca con ellas.

#### Cómo se mide

Sin navegador, con las funciones reales de `avatar.js` (`herramientas/avatar_sin_navegador.mjs`), a 60 cuadros por segundo:

```
node herramientas/medir_avatar.mjs <carpeta con web/> <animaciones.json> salida.json [GLOSAS]
```

Mide en los cuadros de la ventana (peso 1):

- A cuántos mm de la piel queda la punta (en la cabeza, por piezas; en el pecho, con el perfil del torso).
- Cuántos grados se desvía el índice del lugar.
- Cuánto se mete la mano en el torso.

En toda la línea de tiempo de cada glosa mide, **por separado en las tres fases** (la transición desde el reposo, el clip y el regreso al reposo):

- El giro de la mano.
- La velocidad del codo y de la muñeca.
- El largo del antebrazo dibujado entre el de los datos.

Las glosas de la tabla se dibujan también a 30 y 120 cuadros por segundo. Se compara la muñeca en los mismos instantes.

Además mide tres frases con la línea de tiempo real (`construirLinea`):

- una con deletreo y glosas de la tabla;
- una de control;
- una de glosas de la tabla seguidas (NARIZ, YO, OJOS, NOSOTROS, ELLA, YO, NARIZ, ELLA, OJOS), que termina en OJOS.

Una huella de las posiciones dibujadas dice si algo cambió.

El «antes» es una copia de `web/` de main, medida con la misma herramienta.

Las pruebas están en `tests/web/senalar.test.mjs`, con clips sintéticos de `tests/web/sinteticos.mjs`. Una prueba compara el avatar de la rama, con la tabla apagada, con la huella guardada de main (`tests/web/fixtures/huella_avatar_sin_tabla.json`, que se hace con `herramientas/huella_avatar.mjs`). Con `LSM_ANIMACIONES=<animaciones.json>` corren también sobre los datos de verdad.

#### Números

Medidos con el `animaciones.json` con los clips del canal (270 glosas). Las tres cifras de cada celda son mínimo / mediana / máximo en los cuadros de la ventana.

| Glosa | Antes | Después |
|---|---|---|
| OREJAS (piel, mm) | 116 / 123 / 145 | 0.9 / 1 / 1.8 |
| NARIZ | 102 / 109 / 116 | 0.9 / 1 / 1 |
| BOCA | 109 / 109 / 110 | 1 / 1 / 1 |
| OJOS | 148 / 149 / 153 | 11 / 11 / 12 |
| YO | 30 / 40 / 84 | 1.6 / 1.6 / 1.6 |
| ELLA, barbilla | 170 / 187 / 188 | 1 / 1 / 2 |
| NOSOTROS, arco | 211 / — / — | −2.5 / 0.4 / 12.6 |
| TU (índice, °) | 86 / 91 / 113 | 0.1 / 0.4 / 0.6 |
| EL | 77 / 79 / 131 | 3 / 3.7 / 4.6 |
| ELLA, señalar | 59 / 68 / 70 | 3.2 / 4.2 / 4.8 |
| ELLOS / ELLAS | 93 / 97 / 117 | 1.9 / 7.3 / 8.1 |
| USTEDES | 40 / 82 / 118 | 0 / 0.7 / 6.9 |

«—» quiere decir que la punta queda arriba del torso, fuera de su perfil. Al apuntar, el 100 % de los cuadros de la ventana queda a menos de 15°. Las ventanas son las ya acortadas para que las rampas quepan en el clip: BOCA tiene 3 cuadros, OREJAS 5 y TU 20.

**Lo que no cambia:**

- **Transiciones.** En las 12 glosas de la tabla, la transición desde el reposo y el regreso al reposo son las de antes (giro, codo y muñeca iguales). Por ejemplo, NARIZ vuelve al reposo a 448 °/s con el codo a 0.66 m/s, y OJOS a 429 °/s y 0.77 m/s. En la frase de glosas de la tabla seguidas, las transiciones también son iguales a las de antes.
- **Antebrazo.** En ninguna glosa la tabla estira el antebrazo dibujado. Sin la tabla ya hay 56 glosas que lo estiran más de 2 %, porque en los datos la muñeca queda más lejos que el largo del brazo (paso 3 del plan). Esas 56 siguen igual.
- **fps.** La muñeca de las 12 glosas de la tabla sale igual (0 mm de diferencia) a 30, 60 y 120 cuadros por segundo.
- **Peso 0.** Con la tabla apagada y el elipsoide de antes, las 270 glosas y las tres frases salen idénticas a main.
- **Piezas de la cabeza, con la tabla apagada.** Cambia lo dibujado en 5 glosas: BOMBERO (4 cuadros de 162), CIEGO (11), DERECHA (16 de 218), MORELOS (20) y TECHO (65). Sus métricas cambian así:
  - `glosas_hunde_3mm` baja de 2 a 0 (CIEGO 8.5 mm y DERECHA 5.2 mm).
  - La muñeca de TECHO baja de 1.15 a 0.92 m/s.
  - El antebrazo de MORELOS se estiraba ×1.006 y ahora ×1.000.
- **Control.** La frase de control (GRACIAS, deletreo L-S-M, AYUDAR, CASA, HACER) sale idéntica.
- **Letras.** En la frase con deletreo y glosas de la tabla (HOLA, YO, TU, ANA, OREJAS, ELLA, SI), las letras sostenidas quedan idénticas (mano y codo a 0 mm). Cambia el paso a la letra que sigue a TU y a ELLA (130 de 279 cuadros de letra son idénticos): esas glosas terminan con la forma de la D.
- **Resumen.** Brazos con el codo a más de 3 m/s, por fase (transición / clip / regreso): 7 / 0 / 1, igual que antes. Con la muñeca a más de 3 m/s: 57 / 29 / 2. Con giros de más de 3,000 °/s: 4 / 25 / 3. `codo_vel_max_p95` pasa de 1.99 a 2.00.

**El giro de la mano en el clip** (°/s máximos, brazo derecho):

| Glosa | Antes | Después |
|---|---|---|
| ELLOS | 743 | 688 |
| NOSOTROS | 902 | 716 |
| ELLA | 4,311 | 3,823 |
| EL | 499 | 518 |
| TU | 622 | 713 |
| YO | 589 | 696 |
| USTEDES | 634 | 766 |
| NARIZ | 187 | 334 |

La muñeca doblada más de 70° baja en USTEDES (del 24 % de los cuadros al 2 %) y en NOSOTROS (del 12 al 7 %). En YO sube de 0 a 20 %, porque es la orientación de la tabla; `limitarMuneca` la acota y la punta llega a 1.6 mm.

**Lo que empeora:**

- La velocidad del codo dentro del clip, en m/s:

  | Glosa | Antes | Después |
  |---|---|---|
  | OREJAS | 0.72 | 1.02 |
  | NARIZ | 0.79 | 1.43 |
  | BOCA | 0.87 | 1.10 |
  | YO | 1.09 | 1.33 |
  | ELLA | 2.61 | 2.87 |
  | NOSOTROS | 1.72 | 2.86 |

  El codo se desliza a lo más 6° por cuadro dibujado (paso 3 del plan). En TU, EL, USTEDES y ELLOS queda igual o baja.
- NOSOTROS, al empezar el arco (delante del hombro de la mano): con el índice hacia el pecho, ningún codo deja la muñeca doblada menos de 70°. `limitarMuneca` gira la mano y la punta se separa del pecho hasta 12.6 mm por un par de cuadros. Entre dos cuadros del clip, la punta también corta la curva del pecho: se mete hasta 2.5 mm, y la mano hasta 6.2 mm.
- En ELLA, el pico de giro (3,823 °/s) cae en los cuadros 20-21 del clip, en que MediaPipe pone la mano en el pecho. Hay que limpiar esos cuadros en los datos.
- Crear el avatar tarda más en node: de 164 a 375 ms con todas las glosas. Lo que más tarda es NOSOTROS (35 ms) y YO (25 ms), porque la vuelta que pone la punta, la cabeza y el codo se repite hasta 24 veces por cuadro del clip.

#### Con el `modelos/animaciones.json` publicado

Ese archivo no trae los clips del canal. Con el filtro de origen se corrigen:

| Glosa | Clip | Antes | Después |
|---|---|---|---|
| YO (piel, mm) | grabación propia (p2) | 30 / 40 / 84 | 1.6 / 1.6 / 1.6 |
| OREJAS | UAEMex | 213 / 217 / 218 | 1 / 1 / 2.7 |
| TU (índice, °) | grabación propia (p4) | 6.2 / 19 / 30 | 0 / 0.3 / 3 |
| EL | grabación propia (p4) | 140 / 144 / 150 | 3.1 / 4.7 / 7.2 |
| ELLOS | UAEMex | 51 / 93 / 154 | 0.5 / 5.6 / 8.8 |
| USTEDES | UAEMex | 61 / 93 / 129 | 0.3 / 3.1 / 13.9 |

BOCA y ELLA no se corrigen. Medidas con `CUALQUIER_ORIGEN=1` quedarían así:

- BOCA (UAEMex): la punta se queda a 4.1 / 4.8 / 6.2 mm de la boca.
- ELLA (grabación propia, p4): la punta se queda a 1 / 26 / 28 mm de la barbilla, y la mano se mete 6 mm en el torso.

#### Límites

- El torso se mide con su perfil hasta la altura de los hombros. Solo la tabla saca del torso las manos que corrige; ni el torso ni el cuello empujan las demás (paso 3 del plan).
- El codo sigue deslizándose por cuadro dibujado (`codoNatural`, 6° por cuadro). Con la tabla, la muñeca ya no depende de eso, pero el codo dibujado sí cambia un poco con los fps. Eso es el paso 3 del plan.
- Las transiciones de la página siguen sin topes por segundo (eso es el plan de giros y el solucionador, pasos 1 y 3). Como la tabla vale 0 en los bordes del clip, no las cambia.

## N18 · Límites del avatar (2026-12-07)

Tiene dos partes: **la mano** (puntos 1 y 2 de lo que pidió la integrante) y, más abajo, **que nada se atraviese y los largos fijos de los huesos** (punto 3 y la crítica 3).

#### Qué se pidió

1. «Que sepa qué hacer si detecta un giro de 360»: ningún giro de la mano sobre el antebrazo que una persona no pueda hacer (pronación–supinación de unos 160–180° en total), venga de donde venga el clip.
2. «Atrofia sus deditos y parece que tiene la muñeca caída»: topes humanos por dirección para la muñeca (antes era un cono parejo de 70° en `limitarMuneca`) y control de los dedos (rangos, velocidad máxima y, cuando los datos no son confiables, una mano relajada) sin aplanar las formas que importan.

#### Qué hace

Todo está en `web/limites.js` (sin three.js). `avatar.js` lo llama en tres lugares: al preparar el clip, al mezclar poses y al dibujar.

**La mano en tres partes respecto al antebrazo**, cada una con su tope:

| Parte | Eje | Tope |
|---|---|---|
| Giro del antebrazo (pronación / supinación) | el antebrazo; 0 = pulgar hacia el hombro, como al dar la mano | 85° / 90° |
| Doblez hacia la palma / hacia el dorso | meñique → índice de la mano | 75° / 65° |
| Doblez de lado, hacia el pulgar / hacia el meñique | la normal de la palma | 20° / 30° |

- Es `mano = antebrazo · Ry(giro) · Rx(palma) · Rz(lado)`, con el lado en (−90°, 90°].
- El doblez se lleva a una elipse por cuadrante (palma o dorso × pulgar o meñique). Así doblar en diagonal tiene un tope menor que la suma, y la regla es la misma en todos los ángulos: no hay un ángulo donde cambie de regla (punto 5 de la crítica).
- Con el codo casi recto el giro neutro casi no existe, y el hombro también gira la mano. Por eso el tope del giro se abre poco a poco entre 20° y 8° de flexión del codo.
- Con la mano doblada cerca de 90° hacia la palma o el dorso, el giro y el doblez de lado giran casi sobre el mismo eje. Ahí se toma el giro del plan, pasando poco a poco. Solo pasa fuera de los topes del doblez.
- Sin memoria del cuadro anterior: la «guía» (el plan del clip) dice de qué lado está la mano cuando una medida da casi media vuelta. El único brinco posible está justo enfrente de la guía, a 180° del plan.

**El giro, planeado por clip** (`planearMano`), como el prototipo de giros:

- Programación dinámica sobre una rejilla de giros de 5° en todo el clip. El costo de cada giro es el error que queda **después de los topes**, con la palma de los datos o volteada (el volteo de MediaPipe cuesta como 40° de error). Además cuenta un poco el gusto por el giro neutro y la suavidad.
- Lo más que cambia de un cuadro al siguiente es 720 °/s por el tiempo del clip, no por cuadro dibujado.
- La confianza solo se usa al planear: vale 0 en las copias de `rellenarManos` (la mano no se vio), y baja con el codo casi recto y con la muñeca doblada más de 110° (la mano cortada en el borde del video sale de cabeza).
- Con el giro planeado, el doblez es el que deja los dedos apuntando como en los datos, de un solo lado en todo el clip, dentro de su elipse. En los cuadros con poca confianza se toma el de los vistos cercanos.
- Se hace dos veces: primero con el codo que pone la página con las manos de los datos, luego con el que pondrá con las manos ya planeadas.

**El codo ayuda.** `codoNatural` recibe `excesoDeMano`: cuánto quedaría la mano fuera de sus topes con cada codo posible. El codo se acomoda antes que torcer la mano, como hace una persona, que mueve el hombro.

**Los dedos, planeados por clip** (`planearDedos`). `anatomizar` se partió en `angulosDeMano` y `manoConAngulos`, sin cambiar su resultado (diferencia de 2.6·10⁻¹⁵ m en 12,498 manos).

- **Rangos por articulación:** los de `LIMITES`, como antes.
- **Velocidad máxima:** 720 °/s por articulación, en el tiempo del clip. Se reparte entre los dos cuadros vecinos, sin retrasar la seña.
- **Confianza de la forma.** Baja si:
  - hubo que recortar mucho los datos para meterlos en los rangos (40° a 110° en total),
  - un ángulo se aparta de la mediana de sus ±2 vecinos (25° a 60°): es un cambio que va y regresa,
  - la mano se ve de canto (ancho de nudillos entre largo de palma, de 0.28 a 0.12).
- **Cuadros poco confiables:** toman la forma de los cuadros confiables cercanos. Solo si no hay ninguno cerca se acercan a la mano relajada. Así no se aplanan las formas de la seña.
- Las letras del deletreo no pasan por aquí, y los cuadros donde la tabla para señalar toca o apunta no se tocan.

**Transiciones y letras** (`mezclarPlan`, dentro de `mezclarPoses`):

- El giro y el doblez se mezclan como números respecto al antebrazo, así que una transición nunca toma el camino largo respecto al antebrazo. Los dedos también se mezclan como números.
- El marco del antebrazo de referencia gira de una pose a la otra (slerp). En cada extremo sale la pose tal cual.
- Al dibujar, `limitarMano` revisa los topes con ese marco, llevado hacia el antebrazo dibujado solo si los dos se parecen (hasta 30° completo, desde 60° nada). Hoy, en las transiciones, el antebrazo de las poses mezcladas se encoge (hasta 5 cm en PIJAMA) y el dibujado apunta a cualquier lado. Seguirlo hacía girar la mano hasta 10,000 °/s. *(Desde la revisión, en las transiciones que arma la página la mano se pone respecto al antebrazo que se dibuja: ver la Parte 3.)*
- **Las letras conservan su forma y su orientación.** Llevan peso 0 de los topes nuevos y solo el cono de antes. Mezclan con su propio antebrazo, así que cada letra trae su propio giro (punto 1 de la crítica). El reposo también tiene su antebrazo. Su mano cabe en los topes del doblez y, con el codo a 9°, el tope del giro está abierto, así que el reposo no cambia.
- **Tabla para señalar (N17).** Donde toca, la mano conserva el cono de antes y la tabla decide su orientación. Donde apunta en el aire, el tope de giro sigue. En las rampas se pasa poco a poco. `hornear` usa los mismos topes que el dibujo.

**Una vez por clip.** El plan se calcula la primera vez que se usa la glosa (`planearSiFalta`): mediana de 10 ms y máximo de 24 ms por glosa en node. Planear las 279 al cargar tardaba 5 s, y por eso no se hace. *(En esta parte las glosas de la tabla sí se planeaban al cargar; desde la revisión también se planean al usarlas, porque en un teléfono lento la carga tardaba 2.8 s: ver la Parte 3.)*

**Con `OPCIONES_MANO.activo = false`** el avatar dibuja exactamente lo de antes: la huella guardada de las pruebas sigue igual.

#### Cómo se mide

Sin navegador, con las funciones reales de `avatar.js`, a 60 cuadros por segundo:

```
node herramientas/medir_mano.mjs <carpeta con web/> <animaciones.json> salida.json --antes <carpeta> [--fps 30,60,120]
node herramientas/medir_linea.mjs <carpeta con web/> <animaciones.json> salida.json --antes <carpeta>
node herramientas/medir_avatar.mjs <carpeta con web/> <animaciones.json> salida.json
```

- `herramientas/mano_medidas.mjs` mide la mano dibujada respecto al antebrazo dibujado, sin usar `limites.js`, así que mide igual el código de antes.
- El recorrido y la velocidad del giro se miden con la parte de giro de la descomposición giro–balanceo, como `medir_giros` del prototipo, porque no salta con la mano doblada 90°. Solo cuentan los cuadros con el codo doblado más de 25°.
- Un brazo es «imposible» si su giro recorre más de 180°, si pasa más del 10 % de los cuadros fuera de ±100°, o si gira a más de 720 °/s.
- `medir_mano` mide por glosa la línea reposo → glosa → reposo y dos frases de la página (glosa → letra A, letra B → glosa). Con `--antes` compara las letras sostenidas (mm) y los ángulos de los dedos en los cuadros del clip.
- `medir_linea` mide el reposo quieto, una interrupción a media seña y frases con letras (adaptado de `linea_completa` de la revisión del plan).
- El «antes» es una copia de `web/` de esta rama antes de N18.

#### Números

Las dos animaciones: la del rescate con los clips del canal (279 glosas, 558 brazos) y la publicada (263 glosas, 526 brazos). Cada celda dice antes → después.

**Giros imposibles** (brazos):

| | Rescate: toda la línea | Rescate: clip | Publicada: toda la línea | Publicada: clip |
|---|---|---|---|---|
| Brazos imposibles | 295 → 160 | 217 → 68 | 276 → 141 | 244 → 91 |
| Giro que recorre más de 180° | 191 → 21 | 149 → 9 | 204 → 9 | 180 → 4 |
| Más del 10 % fuera de ±100° | 150 → 1 | 143 → 1 | 169 → 0 | 168 → 0 |
| Giro a más de 720 °/s | 283 → 160 | 185 → 65 | 262 → 141 | 211 → 89 |
| p95 del giro, °/s | 4,727 → 1,156 | 2,701 → 844 | 5,238 → 1,103 | 3,604 → 897 |
| Mano a más de 2,000 °/s en el mundo | 44 → 4 | 27 → 1 | 53 → 5 | 40 → 1 |

Lo que queda «imposible» es casi todo velocidad. En las transiciones (0.25 s desde el reposo o hacia una letra) un cambio de giro de 120° ya pide 720 °/s. En el clip, el codo dibujado se desliza por cuadro dibujado.

**Muñeca por dirección** (fracción media de cuadros que pasan el tope, toda la línea; rescate y publicada):

| | Rescate | Publicada |
|---|---|---|
| Hacia el pulgar (> 21°) | 18.3 % → 0.7 % | 22.8 % → 0.6 % |
| Hacia el meñique (> 31°) | 13.1 % → 0.8 % | 11.8 % → 0.4 % |
| Hacia el dorso (> 66°) | 0.9 % → 0.1 % | 0.7 % → 0.1 % |
| Hacia la palma (> 76°) | 0 % → 0.03 % | 0.01 % → 0.02 % |
| Giro fuera de su tope (codo > 25°) | 9.9 % → 0.3 % | 10.8 % → 0.2 % |
| Brazos con algún cuadro más de 5° fuera | 425 → 70 | 430 → 49 |

Lo que queda fuera es de las letras y de donde toca la tabla (que conservan el cono de antes) y de las transiciones con el antebrazo encogido.

**Dedos** (toda la línea):

| | Rescate | Publicada |
|---|---|---|
| p95 de la velocidad máxima, °/s | 6,300 → 720 | 6,300 → 720 |
| Brazos con algún dedo a más de 760 °/s | 296 → 9 | 301 → 3 |
| Brazos a más de 1,000 °/s | 252 → 4 | 259 → 0 |
| Segundos con un dedo a más de 720 °/s | 50.7 → 3.6 | 46.8 → 2.8 |

De los 9 que quedan, 7 son cuadros de glosas de la tabla (EL, ELLOS, USTEDES…) donde actúa la tabla y los dedos no se tocan. Los otros 2 son CONTAR y UÑA (hasta 798 °/s).

**Formas que se conservan.** Fracción de cuadros del clip en que algún ángulo de dedo cambia más de 15°:

| Origen | Cambio |
|---|---|
| Grabaciones propias (webcam) | 2.6 % |
| ITESO | 8.3 % |
| El canal (360p) | 8.0 % |
| UAEMex | 11.2 % (publicada: 10.5 %) |

En la mediana de los cuadros no cambia nada (0°). Cuadros con la forma poco confiable (< 0.5): 3 % en las propias, 9 % en el canal, 11 % en ITESO y 13 % en UAEMex.

**Lo que no cambia:**

- **Letras.** Las letras sostenidas quedan idénticas (0 mm de diferencia en 9,770 cuadros del rescate y 9,205 de la publicada, después de cada glosa). Los cambios de letra a letra siguen como antes: unos 2,200 °/s, que ningún paso toca.
- **Reposo.** Igual que antes (0 mm), y quieto.
- **Tabla para señalar.** La punta queda a 1 mm en OREJAS, NARIZ, BOCA y ELLA (barbilla), y a 1.5 mm en YO (antes 1.6). La desviación mediana del índice: TU 0.3°, EL 2.7°, ELLA 3.8°, ELLOS 7.3° y USTEDES 2.3° (antes 0.7°). La muñeca sale igual a 30, 60 y 120 cuadros por segundo. NOSOTROS: la punta llega a separarse 15.9 mm (antes 13.3) al empezar el arco.
- **Pruebas de antes.** Pasan todas. La de la cabeza que separa dos manos corre con N18 apagado, porque con N18 esas manos (palma al frente, más allá del tope de pronación) se giran y ya no entran en la cabeza.

**Lo que mejora además:**

- `seg_rot_450_total`: 116.7 → 73.4 s en el rescate y 142.2 → 85.9 s en la publicada.
- Brazos con giros de más de 3,000 °/s por fase: de [7, 18, 3] a [0, 0, 0], y de [4, 24, 3] a [1, 0, 0].
- Muñeca doblada más de 70° antes de limitarla: de 8.6 % a 1.4 % de los cuadros.
- Interrupción a media seña: la muñeca brinca 10 mm (antes 45).
- La mano depende menos de los fps: en 20 glosas, la diferencia mediana entre 30, 60 y 120 cuadros/s pasa de 11.7° a 1.0° (máximo de 69° a 38°, en PIES).

**Glosas que se quejaban** (clip, brazo derecho salvo AYUDAR; recorrido del giro / % fuera de ±100° / °/s · doblez palma/dorso/pulgar/meñique · dedos °/s):

| Glosa | Antes | Después |
|---|---|---|
| HACER (canal) | 752° / 82 % / 8,762 · 70/70/70/71 · 6,300 | 119° / 0 % / 650 · 73/64/21/29 · 419 |
| AYUDAR izq. (ITESO) | 444° / 1 % / 8,059 · 69/69/55/69 · 4,523 | 92° / 0 % / 531 · 38/63/19/24 · 564 |
| BRAZO (canal) | 134° / 0 % / 744 · 54/68/26/70 · 3,166 | 85° / 0 % / 432 · 54/10/8/31 · 578 |
| BRAZO (UAEMex, publicada) | 341° / 13 % / 1,003 · 49/36/60/16 · 6,300 | 90° / 0 % / 883 · 49/14/20/30 · 418 |
| PIES (canal) | 100° / 0 % / 786 · 64/−3/15/70 · 1,263 | 64° / 0 % / 323 · 75/−14/14/29 · 618 |
| CREER (UAEMex, publicada) | 453° / 5 % / 6,065 · 70/22/59/70 · 4,800 | 156° / 0 % / 601 · 74/16/19/30 · 720 |
| TU (canal) | 107° / 0 % / 649 · −9/22/9/53 | 65° / 0 % / 291 · 22/14/7/49 |

En este rescate, el brazo izquierdo de NOSOTROS ya no trae la mano falsa (0°). TU y NOSOTROS tienen el meñique o el pulgar fuera del tope donde apunta o toca la tabla.

**Lo que empeora:**

- **Antebrazo estirado más de 2 %** *(medido antes de la parte de cruces; con los largos fijos ya no se estira: 0 brazos)*: de 93 a 102 brazos en el rescate, y de 87 a 100 en la publicada. Son 14 brazos nuevos y 5 arreglados. Pasa en señas con las manos juntas: al acercar la muñeca a su tope, las manos se juntan y el empuje entre manos mueve la muñeca sin el codo. Por ejemplo, en POR-FAVOR los datos doblan la mano hacia el pulgar de 30 a 46°; con el tope de 20°, los nudillos quedan a 4 cm en vez de 7, y el empuje estira el antebrazo 28 %. Lo arregla quitar los empujes (parte de los cruces).
- **Muñeca a más de 3 m/s:** de 32 a 33 brazos, y de 29 a 32. El codo a más de 3 m/s: de 1 a 2, y de 0 a 1.
- **Velocidad de la mano en el mundo en las transiciones:** el p95 al regresar al reposo sube de 597 a 863 °/s, y el de glosa a letra de 1,044 a 1,234 °/s. El camino que respeta el antebrazo no es el más corto en el mundo. Los picos de más de 2,000 °/s sí bajan.
- **USTEDES (canal):** dentro de su barrido el giro todavía recorre 198° (antes 270°). Ahí la orientación la da la tabla.

#### Pruebas

- `tests/web/limites.test.mjs` (17 pruebas):
  - la descomposición va y vuelve;
  - cada tope por dirección, y la mano no se toca si ya cabe;
  - una sola regla continua: barrer el giro ±179° alrededor de la guía, o doblar la mano de 0 a 179°, nunca hace brincar la limitada;
  - el tope del giro se abre poco a poco;
  - peso 0 es el cono de antes;
  - plan del giro con una vuelta y media de los datos y con volteos;
  - dedos: picos, velocidad y cuadros fijos;
  - `manoConAngulos` es `anatomizar`;
  - la mezcla por números;
  - `codoNatural` sin los argumentos nuevos es el de antes;
  - el codo se acomoda.
- `tests/web/mano_avatar.test.mjs` (9 pruebas): el avatar entero sobre clips sintéticos, medido solo con `mano_medidas.mjs`. **Con el código de antes fallan 5:**
  - una vuelta de 360° de los datos: antes recorría 477°;
  - un volteo de palma de 6 cuadros: antes 180°;
  - la muñeca doblada hacia el pulgar: antes 53°;
  - un índice que tiembla: antes 1,282 °/s;
  - de una seña con la palma arriba a la letra A: antes llegaba a 267°.

  Las otras 4 cuidan lo que no debe cambiar: una forma bien vista, las letras, los fps y una mano que dejó de verse.
- `tests/web/senalar.test.mjs` sigue pasando completa. Con `LSM_ANIMACIONES` y la publicada pasa. Con el rescate falla igual que antes: el codo de NOSOTROS va a 3.02 m/s (antes 3.10), que es la parte de cruces y codo.

#### Límites y pendientes

- **Antebrazo encogido en las transiciones** (crítica 3, parte de los cruces). Mientras exista, en esas transiciones lo medido respecto al antebrazo dibujado sale mal. Las 14 transiciones del rescate cuyo giro todavía recorre más de 180° tienen el antebrazo de los datos al 19–41 % de su largo. La mano ya no lo sigue (la referencia es el antebrazo del plan) y se mueve sin picos. En el clip, las 9 que pasan de 180° llegan a 181–198°, apenas más que el rango permitido (175°), porque el codo dibujado no es exactamente el del plan.
- **El codo** se desliza por cuadro dibujado y depende de los fps: de ahí viene casi todo lo que la mano todavía cambia entre 30 y 120 cuadros/s (PIES 38°).
- **Tabla.** En los cuadros en que la tabla toca, el giro y el doblez los decide la tabla, con el cono de antes. Con los topes nuevos, la vuelta de `hornear` no llega a la oreja (en OREJAS de prueba hacían falta 66° hacia el pulgar).
- **Letras.** Las letras M y N están dobladas 70° hacia el meñique, y R pasa el tope de pronación. Se dejaron como están porque la orientación es parte de la letra.
- **Transiciones.** Duran 0.25 s, así que un cambio grande de giro ahí va rápido. Alargarlas cambiaría el ritmo de la página.
- **Topes.** Son valores de la literatura redondeados (`TOPES_MANO`). Si a ojo se ven tiesos, se pueden abrir.

### Parte 2 · Que nada se atraviese y largos de hueso fijos

#### Qué se pidió

3. «No se puede cruzar nada en ningún momento»: un brazo con el otro, una mano con la otra, con el torso, el cuello, la cabeza y el pantalón, en el clip y en las transiciones. Se permite tocar (0–3 mm) pero no atravesar, y se conservan los contactos de la seña (BRAZO, PIES, AYUDAR, POR-FAVOR) y los de la tabla para señalar.
4. De la crítica (punto 3): el antebrazo dibujado se encogía a menos del 60 % en las transiciones, porque `mezclarPoses` mezcla el codo en línea recta y `actualizarCuerpo` usaba los largos de cada pose. Los largos tienen que quedar fijos.

#### Qué hace

- **Un solo modelo de choques** en `web/colision.js` (sin three.js), con las medidas de `cuerpo.js`. Ahí se pasaron las que faltaban de `avatar.js`: el brazo, el cuello, el pantalón y los volúmenes de la palma.
  - El brazo y el antebrazo son cápsulas con el radio con que se dibujan (el antebrazo se afina hacia la muñeca, más el puño de la manga).
  - La mano son sus falanges y los volúmenes de la palma, rellenos de esferas.
  - El torso y el pantalón son el perfil de revolución aplanado; el cuello, un cilindro; la cabeza, sus piezas (cráneo, mentón, nariz, orejas y el casquete del cabello).
  - Para resolver se usa la misma mano con la palma hecha de 6 cápsulas, que es más rápida. Una prueba revisa que nunca vea menos de lo que se hunde la mano dibujada (a lo más 4 mm), aunque en las orillas de la palma puede sobrar hasta 15 mm.
- **Largos fijos.** `crearEsqueleto` guarda el largo del brazo y del antebrazo de cada lado: es la mediana de los datos, que ya vienen con 0.28 y 0.25 m. Todo el dibujo los usa: el clip, las transiciones, el reposo, el plan de la mano (`codosDelClip`) y la tabla (`hornear`). El codo siempre queda en el círculo de esos largos, y la muñeca, al alcance del brazo.
  - Si en los datos un hueso varía más de 1 cm, no vienen de ese esqueleto (pasa en los clips hechos a mano de las pruebas). Entonces ese brazo usa los largos de cada pose, como antes.
- **Se resuelve una vez y se guarda**, como la tabla y el giro:
  - por clip, la primera vez que se usa la glosa (`resolverClip`);
  - por transición, al armar la línea de tiempo (`construirLinea` → `resolverTransicion`), en muestras de 1/60 s del tiempo de la línea.

  Cada pose guarda `correcciones` (cuánto se mueve cada muñeca, con su mano) y `codos` (el codo como punto). Al dibujar solo se interpola: entre dos cuadros, el codo gira sobre su círculo (`codoEntre`). Ya no depende de los cuadros por segundo ni de la velocidad (0.5× o 1.5×). *(Las letras sí dependían, porque buscaban el codo al dibujar; desde la revisión tampoco: Parte 3.)*
- **Cómo separa** (`resolverCruces`):
  1. El codo de partida es el del plan de la mano. Donde la tabla toca, es el que dejó la tabla. En una transición, su ángulo desde el polo (abajo y afuera) va de un extremo al otro.
  2. En el clip, si con ese codo el brazo o el antebrazo entra al torso, al pantalón o al otro brazo, se busca otro codo cercano. Para eso `codoNatural` recibe un costo de choque. El costo pesa poco frente a la mano fuera de sus topes: el codo solo se aparta si así no tuerce la mano. Con 5 veces más peso, los giros imposibles en el clip subían a más del doble.
  3. **Entre brazos**, los cuadros seguidos en que una pieza de un brazo toca una del otro forman un episodio, y los episodios cercanos (0.3 s) forman un grupo. Por grupo se decide **una sola vez quién pasa por delante**:
     - nunca la mano que la tabla tiene tocando o apuntando, ni la de una letra (punto 7 de la crítica: se mueve el otro brazo);
     - si no, el que menos tiene que moverse, probado en los cuadros más hondos.

     El que pasa por delante se aparta en una dirección fija: adelante, sin la parte a lo largo de la pieza del otro. De frente se ve igual, y nunca va hacia el pecho. Dos manos que se tocan de lado se separan de lado, la mitad cada una. En cada cuadro recorre lo justo para quedar a 1.5 mm de las piezas del otro, así lo que se toca sigue tocándose.
  4. **Contra el cuerpo**, el torso, el pantalón, el cuello y la cabeza cuentan como una sola pieza. Así, en la juntura del torso con el pantalón, la normal sale hacia afuera. Cada mano, antebrazo y brazo se empuja fuera moviendo la muñeca, según cuánto la mueve la muñeca a esa pieza (su palanca). Lo que así no sale queda para el codo.
  5. Cada parte se vuelve a calcular desde cero en cada ronda, con las demás puestas, y se suaviza en el tiempo (0.1 s, sin quedar por debajo de lo necesario).
  6. La corrección cambia a lo más 2 m/s en el clip y 1 m/s en las transiciones. *(Desde la revisión, además, no pasa de 10 cm, y el codo es un ángulo que no se escribe de vuelta: Parte 3.)*
- **Al dibujar** (`calcularBrazo`, que sale de `actualizarCuerpo` y es lo que usa el solucionador):
  - la muñeca es la de los datos más la tabla más la corrección, al alcance del brazo;
  - el codo es el guardado, en su círculo; las letras no tienen codo guardado y lo buscaban al dibujar, como antes (desde la revisión, el que se recorrió al armar la línea);
  - si la corrección ladeó el antebrazo, la mano giraba con él (no en la tabla, ni en letras, ni en transiciones). *La revisión quitó ese giro: brincaba en los bordes. Ahora la mano se planea otra vez con el antebrazo dibujado (Parte 3)*;
  - al final, una revisión de la cabeza que mueve milímetros, y el codo la acompaña.
  - Ya no se usan `fueraDeCapsula`, `separarManos` ni `suavizarEmpuje`, que movían la muñeca sin el codo y dependían de los fps.
- `OPCIONES_CRUCES` (en `colision.js`):
  - `activo: false` dibuja como antes de esta parte;
  - `codos: false` no mueve el codo por choques;
  - `soloLargos: true` deja los largos fijos sin separar nada, para medir.

#### Cómo se mide

```
node herramientas/medir_cruces.mjs <carpeta con web/> <animaciones.json> salida.json [GLOSA ...]
```

- Usa la línea de la página (reposo → transición → glosa → regreso) a 60 cuadros por segundo. Mide **lo dibujado** con `colision.js` de esta carpeta, con la distancia exacta a los elipsoides, así que mide igual el código de antes.
- Por par de piezas y fase: los 9 pares entre brazos, y cada pieza contra el torso, el pantalón, el cuello y la cabeza. Contra el torso, el brazo cuenta solo su cuarto de abajo y el codo, porque el hombro se mete en el torso a propósito.
- También mide:
  - el largo dibujado del brazo y del antebrazo;
  - el **contacto conservado**: en los cuadros donde la mano toca la otra mano o el antebrazo ajeno en los datos, si lo dibujado queda a 3 mm o menos;
  - las velocidades;
  - el tiempo de carga.
- `medir_mano.mjs` ahora mide la línea reposo → glosa → reposo con `construirLinea`, porque las transiciones se resuelven ahí.
- El «antes» es esta rama con la parte de la mano ya puesta.

#### Números

Cada celda dice antes → después. R = rescate (279 glosas); P = publicada (263).

**Lo que se atraviesa** (glosas con más de 3 mm en alguna fase):

| | R | P |
|---|---|---|
| Algo atravesado | 225 → 84 | 189 → 91 |
| Contra el torso | 154 → 56 | 151 → 56 |
| … la mano | 85 → 18 | 90 → 19 |
| … brazo o antebrazo | 126 → 49 | 118 → 46 |
| Contra el pantalón | 179 → 16 | 124 → 15 |
| Contra el cuello (máximo) | 7 → 4 (27 → 16 mm) | 6 → 3 (27 → 16 mm) |
| Contra la cabeza (máximo) | 0 → 0 (2.3 → 2.9 mm) | 0 → 0 (2.3 → 0.6 mm) |
| Entre los dos brazos | 52 → 58 | 52 → 64 |
| … antebrazo con antebrazo | 35 → 19 | 39 → 22 |
| … mano con el antebrazo ajeno | 50 → 41 | 46 → 47 |
| … mano con mano | 16 → 42 | 13 → 47 |

Antes, `separarManos` dejaba las manos a 3 cm entre sus esqueletos: no se tocaban. Ahora se juntan a 1.5 mm, y donde se encimaban mucho en los datos quedan hasta unos 25 mm hundidas.

**Largos:**

| | R | P |
|---|---|---|
| Glosas con el antebrazo a menos del 60 % de su largo | 187 → 0 | 118 → 0 |
| Antebrazo fuera de ±2 mm (alguna fase) | 279 → 0 | 263 → 0 |
| Brazo fuera de ±2 mm | 273 → 0 | 252 → 0 |

**Glosas difíciles** (lo más hondo contra el cuerpo / entre brazos, en mm; rescate):

| Glosa | Antes | Después |
|---|---|---|
| BRAZO | 28 / 48 | 6 / 47 |
| PIES | 42 / 0 | 1 / 0 |
| NOSOTROS | 18 / 0 | 7 / 0 (la mano de la tabla en el pecho) |
| TIA | 10 / 0 | 0 / 0 |
| APRENDER | 99 / 95 | 127 / 84 |
| DEPORTE | 80 / 85 | 66 / 83 |
| ESPOSA | 64 / 84 | 46 / 49 |
| TREN | 25 / 0 | 7 / 8 |
| CIEGO | 70 / 75 | 2 / 42 |
| HACER | 74 / 15 | 43 / 12 |
| MAYO | 101 / 24 | 105 / 50 |
| TRACTOR | 99 / 74 | 93 / 62 |
| ESCUELA | 11 / 0 | 1 / 0 |
| CERRAR | 0 / 0 | 0 / 0 |
| GUANTE | 36 / 46 | 0 / 14 |
| AYUDAR | 66 / 71 | 8 / 21 |
| POR-FAVOR | 2 / 14 | 0 / 19 |

Sumado contra el cuerpo en las 17: de 823 a 513 mm en R y de 1,005 a 567 mm en P.

**Contacto conservado:** de 35 % a 25 % en R y de 34 % a 28 % en P (de unos 3,000 cuadros con contacto en los datos). BRAZO pasa de 53 a 82 de 96 cuadros, y TRACTOR de 29 a 77 de 93. POR-FAVOR queda en 0 de 58 y AYUDAR baja de 35 a 16 de 79: ahí las manos quedan separadas de más.

**Lo de la mano (parte 1)** con esta parte puesta (antes → después, R y P):

| | R | P |
|---|---|---|
| Letras sostenidas | 0 mm de diferencia | 0 mm |
| Formas de los dedos en las señas | sin cambio | sin cambio |
| Brazos con giros imposibles, toda la línea | 160 → 183 | 141 → 161 |
| … giro que recorre más de 180° | 21 → 23 | 9 → 16 |
| … en el clip | 68 → 103 | 91 → 121 |
| p95 del giro, toda la línea (°/s) | 1,156 → 1,540 | 1,103 → 1,308 |
| Regreso al reposo (imposibles) | 21 → 15 | 10 → 11 |
| De glosa a letra / de letra a glosa | 112 → 127 / 119 → 144 | 91 → 129 / 109 → 150 |
| Muñeca hacia el pulgar o el meñique (fracción) | igual o menor | igual o menor |

Con solo los largos fijos (`soloLargos`), lo de la mano queda igual que antes (en el clip, 68 → 68 brazos imposibles). Lo que sube viene de mover el codo y la muñeca para separar: con el codo apartándose 5 veces más, los imposibles en el clip llegaban a 151. El peso que queda es el arreglo entre las dos cosas.

**Velocidades:**

- Muñeca a más de 3 m/s, por fase (transición, clip, regreso): de [106, 21, 4] a [108, 8, 1] glosas en R.
- Codo a más de 3 m/s: de [8, 2, 1] a [65, 20, 15]. Esto viene de los largos fijos: antes el brazo se encogía en las transiciones y el codo casi no se movía. Con el codo que pone `codoNatural` al dibujar y los largos fijos sale lo mismo (TIA: 3.5 contra 3.4 m/s). Ahora sí acompaña a la muñeca.
- Interrumpir a media seña: la muñeca brinca 16.6 mm (antes 10.4).
- Frases: glosas seguidas, giro de la mano 1,037 → 951 °/s; de letra a glosa, 318 → 114 °/s. El reposo queda quieto, a 4 mm del de antes (el codo, a 1.7 mm).

**Tiempo** (node, sin otra cosa corriendo):

| | R antes → después | P antes → después |
|---|---|---|
| Crear el avatar (carga de la página) | 0.57 → 0.80 s | 0.34 → 0.46 s |
| Preparar una glosa la primera vez (mediana / p90 / máximo) | 10 / 16 / 24 → 25 / 54 / 116 ms | 10 / 12 / 31 → 25 / 54 / 99 ms |
| Preparar las 279 de una vez | 2.9 → 8.4 s | 2.7 → 8.0 s |
| Armar la línea de una glosa (2 transiciones; mediana / máximo) | 0 / 0.5 → 10 / 44 ms | 0 / 0.5 → 8 / 55 ms |

La página no prepara todas al cargar: cada glosa se prepara la primera vez que se usa.

#### Pruebas

`tests/web/cruces.test.mjs` usa el avatar real y mide con `colision.js`. Con `AVATAR_RAIZ=<carpeta>` prueba otra versión.

- **Fallan con el código de antes** (4 de 5):
  - dos manos encimadas no se atraviesan en el clip: antes 68 mm;
  - una mano que baja por el otro antebrazo: en el clip los brazos casi no entran al cuerpo (≤ 10 mm): antes 45 mm;
  - el brazo y el antebrazo miden siempre lo mismo, también en las transiciones (±2 mm): antes 253 mm al empezar;
  - lo que se separa no depende de los fps (30, 60, 120): antes la muñeca cambiaba 37 mm.
- La quinta revisa que la mano rápida del solucionador no deje pasar un cruce de la dibujada.
- **Con los datos de verdad** (`LSM_ANIMACIONES=…`, las 17 glosas difíciles), pasa con las dos animaciones y falla con el código de antes:
  - largos fijos ±2 mm;
  - PIES a 3 mm o menos;
  - al menos 3 de las 17 sin nada atravesado (R: PIES, TIA, ESCUELA, CERRAR; P: BRAZO, PIES, HACER);
  - contra el cuerpo suman menos de 0.6 m.
- Pruebas que se ajustaron:
  - `senalar.test.mjs` compara el antebrazo con su largo fijo y no con el de las poses mezcladas;
  - la prueba de los empujes de antes corre con esta parte apagada;
  - `huella_avatar.mjs` apaga esta parte, como la de la mano.
- La prueba de la tabla con datos de verdad pasa con la publicada. Con el rescate falla, como ya fallaba: ahora el codo de TU va a 3.2 m/s en la transición; antes era el de NOSOTROS, a 3.0. Es el codo que ya no se encoge (arriba).

#### Límites y pendientes

- **No todo queda sin cruces.** Siguen 84 glosas en R (91 en P) con algo a más de 3 mm. Los casos que quedan:
  - **un brazo casi estirado que cruza la panza** (BAILAR, TRACTOR, DAR, MAYO: la mano del otro lado de la cadera): ningún codo lo saca, y habría que adelantar mucho la muñeca;
  - **los dos brazos cruzados frente a la cara** (APRENDER, DEPORTE, ABRAZAR): APRENDER empeora contra el torso (99 → 127 mm);
  - **manos muy encimadas en los datos** (POR-FAVOR, BRAZO, COCINAR): mano con mano queda hasta unos 25 mm, y en 42 glosas pasa de 3 mm (antes 16, porque antes las manos no se tocaban);
  - en las transiciones con manos juntas todavía se atraviesan 2–3 cm.
- **Contacto conservado:** bajó de 35 % a 25 %. Donde dos manos se encimaban mucho, la separación más corta las deja a más de 3 mm en otros cuadros.
- **Lo de la mano:** los brazos con giros imposibles en el clip suben de 68 a 103 (R) y de 91 a 121 (P). Lo pendiente es volver a planear el giro de la mano (`planearMano`) con el codo y la muñeca ya separados. *(La revisión lo hizo, sin tocar los cuadros de la tabla: Parte 3.)*
- **NOSOTROS:** la mano de la tabla entra 7 mm en el pecho (los nudillos). La tabla no se toca a propósito.
- **Tiempo:** preparar una glosa tarda unas 2.5 veces más (25 ms de mediana, hasta 116 ms). Armar la línea agrega unos 10 ms por glosa al darle «reproducir». *(Medido con la CPU frenada, la página se congelaba hasta 1 s; la revisión lo bajó: Parte 3.)*
- **A ojo:** vista de lado, el brazo que pasa por delante puede verse adelantado; el codo se mueve más en las transiciones; la mano empieza a apartarse unos 0.1 s antes de tocar.

### Parte 3 · Revisión

Tres revisores encontraron 18 problemas en las dos partes. Aquí está qué se corrigió, cómo, y los números finales. Cada cifra dice **N17 → antes de la revisión → final**; R = rescate (279 glosas), P = publicada (263). Lo que no se corrigió está al final.

#### Qué se corrigió

1. **La mano giraba de golpe** (hasta 60° en un cuadro) al pasar de la transición al clip, del clip al regreso y al interrumpir con «Repetir». Al dibujar, la mano giraba con el antebrazo si la separación lo había ladeado, pero eso se prendía y se apagaba con umbrales (en el clip sí, en la transición no, con 0.1 mm de corrección sí, con menos no).
   - Se quitó ese giro (`girarConAntebrazo`).
   - Antes de la última ronda de `colision.js`, la mano del clip **se planea otra vez** (`replanearMano`, la misma programación dinámica de la Parte 1) con el antebrazo que se va a dibujar: el codo apartado y la muñeca separada. La última ronda separa ya con esas manos. Los cuadros de la tabla no se tocan; el plan llega a ellos sin brincos.
   - En las transiciones que arma la página, **la mano se pone respecto al antebrazo que se dibuja** (`colocarEnTransicion`): sus ángulos (giro, palma, lado) se mezclan como números entre los de la mano *dibujada* en cada extremo. Así en los extremos sale exactamente lo dibujado, también al interrumpir a media seña o a media transición.
   - Esto también quitó las vueltas de 300–400° en las transiciones (CABEZA, ABUELA, ROPERO, APRENDER), que pasaban porque la mano se medía con un antebrazo que podía apuntar a 118° del dibujado.
2. **El codo daba media vuelta en un cuadro** (hasta 21 cm en MAYO) en las transiciones, y en el clip había picos de un cuadro (hasta 14 cm). El solucionador guardaba el codo llevado al punto más cercano del círculo; cuando la corrección volvía a 0 el codo no regresaba, y con el brazo casi estirado (el círculo muy chico) cambiaba de lado.
   - Ahora el codo es un **ángulo en su círculo**: el de partida más lo que lo aparta `ajustarCodos`, que va suave y a lo más 360 °/s. Con cada corrección el codo se pone desde ese ángulo y no se escribe de vuelta.
   - Los codos se calculan otra vez con las correcciones que de verdad quedan después del tope de velocidad.
   - Las pruebas de separar respetan el alcance del brazo (antes la prueba creía que mover la muñeca más allá del alcance sacaba el brazo del cuerpo, y la corrección crecía sin tope).
3. **Separar alejaba la muñeca hasta 27 cm** de donde la pone la seña. Ahora la corrección no pasa de **10 cm** (`CORRECCION_MAXIMA`) y se guarda lo que de verdad mueve la muñeca. Lo que con eso no se separa queda para revisar a ojo. (Con 6 cm, las manos encimadas de la prueba sintética ya no se separaban.)
4. **Los contactos de la seña.** En la última ronda, lo que pedía un cuadro pasaba entero a sus vecinos, y las manos quedaban separadas de más. Ahora en el clip pasa entero solo desde las poses de en medio y a la mitad desde los cuadros vecinos (lo que cubre el instante de en medio al interpolar). El contacto conservado sube de 25 % a 48 %, y POR-FAVOR se toca en 23 de 55 cuadros (antes 0).
5. **La tabla para señalar.**
   - En sus rampas la mano tampoco se separa: ahí la mano y el antebrazo son los que dejó la tabla. Medidos con otro antebrazo, la mano doblada cerca de 90° brincaba entre dos cuadros.
   - Los dedos tienen la velocidad máxima también en los cuadros de la tabla, salvo el índice, con el que toca o apunta. EL pasa de 1,575 a 761 °/s, ELLOS de 1,405 a 720, USTEDES de 1,218 a 753, BOCA de 908 a 720.
6. **Las letras dependían de los cuadros por segundo.** El codo de la mano que deletrea se buscaba al dibujar, desde el del cuadro anterior. Ahora el camino del codo en cada corrida de letras se recorre una vez al armar la línea, en muestras de 1/60 s, y al dibujar se interpola. A 60 cuadros por segundo es lo mismo que antes; a 30 o 120 (o a 0.5× y 1.5×) ya no cambia. La transición que sigue a la última letra sale de ese codo.
7. **El teléfono lento.**
   - Las glosas de la tabla se planean la primera vez que se usan, no al cargar.
   - La línea se arma sin planear nada. Cada segmento (su clip y su transición sin cruces) se prepara la primera vez que se dibuja, o antes, en los ratos libres de la página (`prepararEnEspera`).
   - Las transiciones ya resueltas se guardan por pareja de poses: repetir una frase no las vuelve a resolver.
   - Lo que tarda preparar un segmento no cuenta como tiempo de la animación, así la transición no se salta.
8. **Herramientas.** `medir_avatar` mide el antebrazo estirado contra el largo fijo (antes daba 404 brazos «estirados»; ahora 0). `medir_cruces` y `cruces.test` toman el largo de la palma de `PALMA_AVATAR`. `medir_cruces` cuenta en la línea el tiempo de preparar sus segmentos.

#### Números finales

**La mano** (`medir_mano.mjs`, línea reposo → glosa → reposo, más glosa → letra y letra → glosa, a 60 cuadros por segundo):

| | R | P |
|---|---|---|
| Brazos imposibles, toda la línea | 295 → 183 → 37 | 276 → 161 → 36 |
| … giro que recorre más de 180° | 191 → 23 → 4 | 204 → 16 → 1 |
| … en el clip | 217 → 103 → 20 | 244 → 121 → 17 |
| … al regresar al reposo | 81 → 15 → 0 | 49 → 11 → 0 |
| p95 del giro, toda la línea (°/s) | 4,727 → 1,540 → 741 | 5,238 → 1,308 → 739 |
| Muñeca hacia el pulgar más allá del tope (fracción de cuadros) | 18 % → 0.45 % → 0.2 % | 23 % → 0.47 % → 0.15 % |
| Brazos con algún cuadro más de 5° fuera de los topes | 425 → 96 → 17 | 430 → 87 → 15 |
| Brazos con algún dedo a más de 720 °/s | 302 → 73 → 71 | 306 → 75 → 76 |
| Letras sostenidas (diferencia con N17) | 0 mm (9,770 cuadros) | 0 mm (9,205 cuadros) |

En el paso de una glosa a una letra y de una letra a una glosa siguen 101–122 brazos «imposibles»: casi todo es velocidad, porque esas transiciones duran 0.25 y 0.12 s y las letras van con su propia orientación.

**Brincos** (`revision/brincos.mjs`: un paso de un cuadro dibujado más de 3 veces mayor que los vecinos y de más de 12 mm o 12°):

| | R | P |
|---|---|---|
| Glosas con algún brinco | 11 → 46 → 5 | 9 → 48 → 4 |
| … con la mano girando más de 15° en un borde de segmento | 0 → 16 → 0 | 0 → 18 → 0 |
| Codo más de 100 mm en un cuadro | 0 → 11 → 7 | 0 → 9 → 4 |

Los 7 codos de más de 100 mm por cuadro (CREER, ROPERO, CABEZA…) son transiciones rápidas desde el reposo, con la muñeca a 75–85 mm por cuadro. Ya no son brincos: los cuadros vecinos se mueven parecido. Antes de N18 el antebrazo se encogía y el codo casi no se movía.

- MAYO: el codo pasa de 207 a 67 mm en un cuadro. TRACTOR, de 146 a 44. APRENDER, de 165 a 62. DERECHA, de 149 a 56.
- La mano en el borde: CANSADO de 58° a 5°, TAXI de 53° a 1.5°.
- **Al interrumpir** (`revision/interrumpir.mjs`; 212 casos en P y 224 en R, a media transición, al 40 % y al 80 % del clip y a medio regreso): en el primer cuadro la mano queda igual (0.0°, 0.0 mm en todos). Antes, 11 y 12 casos giraban más de 10° (AYUDAR 39°, ACTOR 31°).
- **Cuadros por segundo**: la mano y el codo, dibujados a 30, 60 y 120 cuadros/s, quedan iguales en las frases con letras (`revision/frases_fps.mjs`: 0°, 0 mm). Antes, la Ñ cambiaba 46° y el codo 23 cm, y YO + M N R + OREJAS movía el codo 20 cm.

**Cruces** (`medir_cruces.mjs`, glosas con algo atravesado más de 3 mm en alguna fase):

| | R | P |
|---|---|---|
| Algo atravesado | 231 → 84 → 80 | 199 → 91 → 80 |
| Contra el torso | 192 → 56 → 38 | 181 → 56 → 40 |
| Contra el pantalón | 188 → 16 → 18 | 138 → 15 → 14 |
| Contra el cuello | 8 → 4 → 4 | 7 → 3 → 4 |
| Entre los dos brazos | 47 → 58 → 62 | 48 → 64 → 68 |
| … mano con mano | 17 → 42 → 54 | 12 → 47 → 57 |
| … antebrazo con antebrazo | 34 → 19 → 22 | 37 → 22 → 26 |
| Contacto conservado | 32 % → 25 % → 48 % | 29 % → 28 % → 48 % |
| Antebrazo a menos del 60 % o fuera de ±2 mm | 187 → 0 → 0 | 118 → 0 → 0 |
| Lo más hondo (mm) | 112 → 127 → 140 (MAYO) | 112 → 138 → 140 (MAYO) |

- Mano con mano sube porque las manos ahora se tocan más (el contacto conservado se duplica) y en algunos cuadros quedan unos milímetros adentro.
- Glosas limpias en N17 que ahora pasan de 3 mm: en R, 3 (LIMPIAR, UÑA, CORRER; antes de la revisión eran 5); en P, 4 (AMAR, CUADERNO, GOMA, UÑA; antes 6). AVION, DESAYUNO y BAJA-CALIFORNIA ya no se cruzan.
- **Glosas difíciles** (lo más hondo en mm, R): BRAZO 62 → 47 → 45; PIES 47 → 1 → 0; TIA 12 → 0 → 2; ESCUELA 21 → 1 → 0; CERRAR 70 → 0 → 0; AYUDAR 79 → 21 → 25; CIEGO 112 → 42 → 77; GUANTE 49 → 14 → 45; MAYO 103 → 105 → 137; APRENDER 99 → 127 → 140; TRACTOR 99 → 93 → 74.
- **La muñeca movida por separar** (`revision/corr.mjs`): ninguna glosa a más de 10 cm (antes 46 en R y 50 en P, y 4–6 a más de 20 cm). 52 glosas llegan al tope de 10 cm: ahí puede quedar algo atravesado.
- **La revisión final de la cabeza** (lo que mueve al dibujar; `revision/red.mjs`): 2 glosas pasan de 3 mm en cada animación (antes 4). En P, SECRETARIA mueve 10 mm en un cuadro (antes 11.5).

**La tabla para señalar** (`medir_avatar.mjs`, R): OREJAS, NARIZ, BOCA y ELLA (barbilla) siguen tocando a ~1 mm, y YO a 1.5 mm. El índice se desvía en mediana 0.3° (TU), 2.7° (EL), 3.8° (ELLA), 7.3° (ELLOS) y 2.1° (USTEDES). La muñeca es la misma a 30, 60 y 120 cuadros/s.

**Tiempo.** En Chrome, con la CPU frenada 4 veces (como un teléfono lento; `revision/servir/medir.html` y `revision/lento.sh`), N17 → antes de la revisión → final:

| | R | P |
|---|---|---|
| Crear el avatar (cargar la página) | 1.2 s → 2.9–3.2 s → 0.65 s | 0.75 s → 1.5 s → 0.59 s |
| Darle «reproducir» a CASA AYUDAR HACER BRAZO POR-FAVOR + HOLA, hasta el primer cuadro | 0 → 1.0–1.1 s → 0.23–0.27 s | 0 → 0.95 s → 0.37–0.41 s |
| … la misma frase otra vez | 0 → 0.15–0.18 s → 0 s | 0 → 0.11 s → 0 s |
| Una glosa nueva, hasta el primer cuadro (mediana / máximo) | 0 → 0.14 / 0.55–0.67 s → 0.12 / 0.43 s | 0 → 0.12 / 0.54 s → 0.12 / 0.44–0.47 s |

- En N17 no había nada que preparar, pero el codo y los empujes se calculaban en cada cuadro dibujado.
- Las otras glosas de la frase (1.2 s en total) se preparan en los ratos libres mientras corre la primera. Cada una sigue tardando unos 0.12–0.5 s con la CPU frenada, así que puede trabar algunos cuadros si la página no tuvo tiempo libre antes de llegar a ella.
- En node, crear el avatar con el rescate tarda 0.21 s (antes 0.80 s), y preparar una glosa con su línea, 38 ms de mediana y 198 ms el máximo (antes 36 y 140 ms).

#### Pruebas nuevas

`node --test tests/web/*.test.mjs`: 186 pruebas, 184 pasan y 2 se omiten (las de datos de verdad). `pytest`: 258 pasan.

- `tests/web/cruces.test.mjs`:
  - **ni el codo ni la mano brincan** (BRAZO, la estirada y las manos juntas);
  - **de una seña a letras y de vuelta**, el codo y la muñeca no brincan;
  - **al interrumpir**, el primer cuadro es el último dibujado (muñeca y codo < 1 mm, mano < 1°);
  - **lo que separa** cambia a lo más 2 m/s y no pasa de 10 cm;
  - **una mano metida en el torso** sale de él.

  Con el código de antes de la revisión fallan las cinco. Con el código roto a propósito, como lo hicieron los revisores, también fallan: sin el tope de velocidad, sin el empuje contra el cuerpo, o sin resolver las transiciones.
- `tests/web/mano_avatar.test.mjs`:
  - las letras sostenidas no cambian de **orientación** (con una M doblada 50° hacia el meñique), que falla si la letra toma los topes nuevos;
  - **las letras se dibujan igual a 30, 60 y 120 cuadros/s**, que falla con el código de antes.
- `tests/web/limites.test.mjs`: en una ventana de la tabla, el índice no se toca y los demás dedos tienen la velocidad máxima. Falla con el código de antes.
- La prueba de datos de verdad de `cruces.test.mjs` cuenta las glosas difíciles «limpias» a 5 mm y no a 3. Con el tope de 10 cm, HACER (P) queda con 4 mm del brazo en el torso. PIES sigue a 3 mm o menos.

#### Lo que no se corrigió

- **Cruces que quedan**: 80 glosas en cada animación con algo a más de 3 mm. Son los brazos casi estirados que cruzan la panza (MAYO, TRACTOR, BAILAR), los brazos cruzados frente a la cara (APRENDER, DEPORTE, CIEGO) y manos muy encimadas. Lo más hondo sube a 140 mm (MAYO).
- **Cruces nuevos**: UÑA, LIMPIAR y CORRER (R) y CUADERNO, GOMA, UÑA y AMAR (P) estaban limpias en N17 y ahora pasan de 3 mm (9–31 mm). GOMA y UÑA ya se cruzaban solo con los largos fijos. Entre brazos y mano con mano subieron.
- **La red final de la cabeza** todavía mueve 10 mm en un cuadro en SECRETARIA (P) y 7 mm en CASA (P), y 5 mm en OREJAS. El modelo de la mano con que se separa y el de la red no son iguales. Probé revisar también los instantes entre dos cuadros con la mano cerca de la cabeza, y no cambió nada; no lo dejé.
- **Dos modelos del torso** (crítica de la revisión): el plan de la mano y la tabla buscan el codo con la caja `TORSO_CODO`, y el dibujo con el perfil de `cuerpo.js`. Ya no importa para la mano, porque se vuelve a planear con el codo dibujado, pero las dos medidas siguen existiendo.
- **El codo en las transiciones desde el reposo** puede ir a más de 3 m/s (TU 3.28 m/s en R). La prueba de datos de verdad de la tabla con el rescate falla por eso, como ya fallaba antes de la revisión y en N17. Viene de los largos fijos y de transiciones de 0.25 s.
- **Mano y letras.** En el paso de una glosa a una letra, y de una letra a otra (0.12 s), la mano todavía gira rápido (hasta ~2,000 °/s): las letras tienen su orientación y no se tocan.
- **El brazo casi recto.** Con el codo casi recto el tope del giro se abre. Al doblarse el codo en una transición, el tope se cierra rápido y la mano puede girar 40° en un cuadro (lo vi en una prueba sintética con la mano al otro lado de la cadera; en los datos de verdad, MAYO tiene un brinco de 16° en el clip).
- **El tiempo con la CPU frenada.** Una glosa nueva todavía tarda ~0.12–0.5 s en prepararse. Para no trabar nada habría que prepararla en un Worker (el plan no usa three.js); no lo hice.
- **Las ligas de `.venv`, `datos` y `modelos`** de la copia de trabajo aparecen sin seguimiento en git. No pude cambiar `.gitignore` (no es de los archivos que me tocan). Al hacer el commit hay que agregar solo `web/`, `tests/web/`, `herramientas/` y los documentos, sin `git add -A`.

### Parte 4 · Límite dentro del movimiento (rondas 2 y 3, revisión de la integrante)

La integrante revisó la ronda 1 a ojo (rescate, 279 glosas). Lo central: «BRAZO se sigue cruzando, casi igual. ¿Qué no habíamos dicho que te ibas a meter a los límites del avatar en sí? ¿Ahora qué hace si detecta un movimiento donde va a cruzar los brazos?»; CARPINTERO «ya no cruza las manos, pero ya no hace bien la seña»; POR-FAVOR «pone una mano atrás de la otra»; ACTOR «le falta marcar más el balanceo»; TAXI «los dedos siguen sin estar bien». Aprobó CONSTRUIR, ABRAZAR, ACTOR (en esencia), TÍA, HOLA y el deletreo y CABEZA. Y propuso: **antes de acomodar los brazos, ver si se van a cruzar y subir primero el que cruza y luego el otro.** Esta parte solo toca los límites del avatar; lo que falla por el clip (manos que faltan en CANSADO, PIES, MAYO, TRACTOR, PAPÁ) no se arregla aquí (ver «PIES» abajo).

La **ronda 2** cambió el empuje con tope por una regla dentro del solucionador. Dos revisores la midieron y encontraron problemas serios: brincos nuevos de 15 a 25 cm en un cuadro (CONSTRUIR, DEPORTE → AUTOBÚS), una revisión al dibujar que movía hasta 20 cm sin memoria, manos que se tocan quedando a varios centímetros por la muñeca de 7.2 cm, CONSTRUIR (47 cm) y ABRAZAR (40 cm, ya sin cruzar) deshechas, POR-FAVOR con una mano detrás de la otra por 0.8 mm de ruido, y «Repetir» girando la mano 35° en CONSTRUIR. La **ronda 3** corrige eso. Cada cifra dice **N17 → ronda 1 (e10bca2) → ronda 2 → ahora**; R = rescate (279 glosas), P = publicada (263); a 60 cuadros por segundo en la línea reposo → glosa → reposo, salvo donde se dice. Las de N17, ronda 1 y ronda 2 se midieron cada una con su muñeca (la de 7.2 cm); las de ahora, con la de 5 cm.

#### Qué hace ahora, en palabras sencillas

1. **Una muñeca de verdad** (`web/cuerpo.js`, `BRAZO.muneca`): el antebrazo se afina hasta una muñeca de 5 cm (antes 7.2 cm, más ancha que la palma). Se dibuja y se mide igual. Con la de antes, dos manos palma con palma tenían que quedar a 7 cm para que las muñecas no se atravesaran.
2. **La regla, brazo por brazo** (`web/colision.js`, `resolverSerie`), una vez por clip y por transición:
   - el brazo como lo pide el clip; si nada choca, se queda así;
   - si la mano queda dentro de algo, sale lo justo y se queda tocando;
   - el codo se acomoda (programación dinámica para toda la seña, sin cambiar de lado de golpe);
   - **(nuevo)** donde ni así, el brazo se empuja **en orden en el tiempo**: cada instante sale de lo que tenía el anterior, que se va quitando poco a poco, y si algo entra se empuja **lo justo desde ahí**. Se mueve el antebrazo entero (muñeca y codo juntos) en vez de solo la muñeca, que con la palanca tenía que moverse el doble; el brazo de arriba, primero solo con el codo. Se prueban pocas direcciones y se queda la que menos cambia la seña: **hacia adelante o atrás cuenta menos** que de lado o arriba y abajo, porque de frente casi no se ve (y es lo que MediaPipe mide peor);
   - de atrás hacia adelante, lo que pide un instante se empieza a poner antes, para que no aparezca de golpe: lo que la regla mueve la muñeca cambia, **como vector**, a lo más 0.6 m/s en el clip y 0.8 m/s en las transiciones, y lo que aparta el codo a lo más 0.9 m/s. (En la ronda 2 solo se cuidaba el tamaño, y entre dos instantes que empujaban en direcciones distintas había brincos.)
3. **Quién va adelante** (`ordenDe`): lo dice la profundidad del clip **donde se cruzan los antebrazos**; si ahí no se sabe (menos de 1.5 cm de diferencia), la de las muñecas; si el cuerpo ya empujó un brazo claramente hacia adelante (más de 5 cm, como en CONSTRUIR, donde el brazo izquierdo pasa por la panza), ese. Contra otro brazo, cada pieza sale **por su lado** (una mano que se apoya en el otro antebrazo sigue encima de él); dos antebrazos en X, por delante. Dos manos palma con palma se acomodan **las dos, la mitad cada una, de lado**, si así basta con poco (8 cm); si no (por ejemplo con los pulgares cruzados), una por delante.
4. **Entre dos instantes guardados** (`afinar`): se revisa lo que se va a interpolar (a la mitad, a un cuarto y a tres cuartos, otra vez con las muestras nuevas). Lo que entra se arregla con un **arreglo chico** (lo justo desde lo interpolado, sin pasar de lo que la muñeca puede cambiar en ese tiempo); si no alcanza, ese cuadro del clip se resuelve **otra vez con tres instantes** y solo como último recurso con un empuje mayor.
5. **Al dibujar** (`reglaAlDibujar`) ya no hay empuje grande: solo una red de milímetros (a lo más 5 mm). Actúa en 1 de 48,502 cuadros (R) y 4 de 44,260 (P).
6. **Escalonar** (la idea de la integrante, sin cambios de fondo): si en una transición los brazos se cruzan en el camino, primero va el que cruza y luego el otro; al preparar se comprueba con la regla y, si el otro orden o moverlos a la vez corrige menos, se usa ese. Arreglado: el brazo que va después toma también su propio antebrazo del plan y el codo de la tabla (antes los tomaba del brazo que va primero).
7. La mano se vuelve a planear con el antebrazo que de verdad se dibuja (`replanearMano`) y, si después la regla cambia más de 3 cm, otra vez (en TRACTOR el primer plan tenía el codo dentro del pecho y la mano se planeaba para un antebrazo que luego no se dibujaba).

#### Números

**Cruces** (`medir_cruces.mjs`, glosas con algo atravesado más de 3 mm en alguna parte de la línea):

| | R | P |
|---|---|---|
| Algo atravesado | 231 → 80 → 0 → **0** (lo más, 2.1 mm) | 199 → 80 → 0 → **1** (DEPORTE, 14 mm entre las manos) |
| A 30 y 120 cuadros/s | 0 y 0 | (no medido) |
| La regla al dibujar actúa | (ronda 2: 27 cuadros, hasta 68 mm) → **1 cuadro, 4 mm** | (ronda 2: 31, hasta 197 mm) → **4 cuadros**; en 3 no alcanza (DEPORTE) |
| Contacto conservado | 32 % → 48 % → 47 % → **40 %** | 29 % → 48 % → 42 % → **39 %** |
| Largos de hueso | siempre fijos | siempre fijos |

POR-FAVOR se toca en 58 de 58 cuadros; BRAZO 61/87 (ronda 2: 67/96); **AYUDAR 0/79** (ronda 2: 60/80): sus manos ya no se atraviesan pero quedan separadas.

**¿Cambia la seña?** (`medir_desviacion.mjs`, ahora por brazo: «con choque» si ese brazo entra en algo en el clip sin la regla; «cerca», a 0.2 s o menos; «lejos», lo demás). R: 10,324 brazos-cuadro lejos, 1,468 cerca y 5,986 con choque.

| R | N17 | ronda 1 | ronda 2 | ahora |
|---|---|---|---|---|
| Con choque: p95 / lo más (mm) | 48 / 84 | 100 / 100 | 171 / 453 | **163 / 412** |
| Con choque y la muñeca movida más de 2 × lo hondo + 3 cm | 15 | 351 | 693 | **569** |
| Cerca: p95 / lo más | 7 / 75 | 47 / 100 | 74 / 303 | **66 / 298** |
| Lejos: lo más | 277 | 68 | 108 | **170** |
| Glosas con más de 100 mm con choque | 0 | 0 | 49 | **50** |

En P: con choque p95 49 → 100 → 171 → **182 mm**, lo más 84 → 100 → 497 → **593 mm**.

Por glosa (lo más que se mueve la muñeca, R, ronda 2 → ahora): CONSTRUIR 453 → **243**, ABRAZAR 399 → **183** (sigue cruzada; se aparta al entrar al cruce), ACTOR 81 → **28**, TÍA 9 → 9, CABEZA 9 → 9, CARPINTERO 152 → **130** (N17 65), POR-FAVOR 78 → **38**, PAPÁ 342 → **132**, TAXI 180 → 255, BRAZO 97 → 107, AYUDAR 146 → **338**, APRENDER 407 → 409. En resumen: las aprobadas cambian mucho menos que en la ronda 2, pero en total la regla sigue moviendo tanto como en la ronda 2; donde el clip mete un brazo muy dentro del cuerpo (APRENDER, DEPORTE, BANDERA, TRACTOR) la muñeca se mueve 25 a 40 cm.

**Brincos** (un paso de un cuadro de más de 12 mm o 12° y 3 veces mayor que los vecinos): glosas con alguno 11 → 5 → 13 → **7** (R) y 9 → 4 → 11 → **11** (P); a 30 y 120 cuadros/s, 9 y 5 (R). Ninguna de las aprobadas. Quedan DERECHA (al entrar al clip, 15 cm), DEPORTE, ESPOSA, BUENOS-DÍAS, CHISTOSO, TRACTOR y TAXI (R), y TAMAULIPAS, HELICÓPTERO, BARCO y otras (P).

**«Repetir» a media seña** (las 279 glosas al 50 %; CONSTRUIR, BRAZO y ABRAZAR también al 25 y 75 % y a media transición): la muñeca y el codo 0 mm; la mano, lo más 1.6° (ronda 2: CONSTRUIR 35°).

**La mano** (`medir_mano.mjs`): brazos con giros imposibles en toda la línea 295 → 37 → 63 → **45** (R) y 276 → 36 → 61 → **42** (P); giro que recorre más de 180°, 4 → 5 → **4** (R) y 1 → 3 → **1** (P).

**Escalonar** (R: 836 transiciones; P: 788): con los dos brazos a la vez se cruzarían en el camino 14 (R) y 10 (P); se escalonan 14 y 8 (primero el que cruza 11 y 2; primero el otro 3 y 6). Al preparar, con la regla: el orden decidido 11 y 3, el otro orden 2 y 4, a la vez 1 y 1. Los retrasos siguen siendo cortos (casi siempre 0.06 s).

**Letras**: idénticas a la ronda 1 (0 mm), también HOLA, M N R, J Z Ñ y el abecedario.

**Tiempo** (preparar todos los clips, node, un solo proceso, misma máquina): R 10.2 s (ronda 1) → 20.0 s (ronda 2) → **40.3 s**; P 9.2 → 16.5 → **40.9 s**; mediana por glosa 29 → 47 → **90 ms**; lo más 0.16 → 0.54 → **1.3 s** (R, DEPORTE) y 0.11 → 0.50 → **1.6 s** (P). Cada glosa se prepara la primera vez que se usa.

**ACTOR y TAXI** (sin cambios en esta ronda): el tope de 720 °/s no aplana el balanceo de ACTOR; lo que se perdió respecto a N17 es el doblez de lado de la muñeca, más allá del tope humano. Los dedos de TAXI difieren del clip lo mismo en las tres versiones: es el clip.

**PIES**: el clip del canal que vio la integrante (`animaciones_limites.json`, hecho a las 00:21 del 7 de diciembre) tiene la segunda mano en 0 de 28 cuadros. El arreglo de datos ya existe: el PR #60 (unido en `main`) tapa el dibujo del pie antes de MediaPipe y desactiva la regla de «manos encimadas»; con él el corte trae las dos manos en 11 de 28 cuadros (`datos/secuencias_canal.npz`). Además, el trabajo de acercamiento al video (`nadia/canal-acercamiento`, sin commit todavía) llega a 24 de 28. La vista del rescate no se volvió a generar con eso. Esta parte no toca datos: el avatar dibuja las manos que trae el clip.

#### Pruebas

`tests/web/cruces.test.mjs`:
- **nuevas (ronda 3)**: al dibujar, la regla nunca mueve una muñeca más de 5 mm (cinco clips sintéticos, a 30, 60 y 120 cuadros/s); dos manos encimadas en los datos siguen tocándose (a 1 cm o menos); si el regreso se escalona, en lo dibujado arranca primero el brazo que dice la decisión; con datos de verdad, las aprobadas (y CARPINTERO) no brincan y la regla no las mueve más que un tope (CONSTRUIR 32 cm, ABRAZAR 20, ACTOR 4, TÍA 11, CABEZA 2, CARPINTERO 15; en la ronda 2 eran 45, 42, 8, 10, 1 y 15);
- **quién va adelante**: el caso de dos antebrazos en X ahora dice en el comentario que donde se cruzan quedan a casi la misma profundidad y decide la de las muñecas;
- **pendiente** (marcada como `todo`, se corre pero no falla): en la «estirada», al regresar al reposo la mano derecha gira unos 35–39° en un cuadro;
- con datos de verdad (`LSM_ANIMACIONES`), las 17 glosas difíciles: pasan las 17 en R; en P falla DEPORTE (14 mm).
- Todas las demás siguen pasando (sin tope, toda la línea a 30/60/120, escalonar, letras, «Repetir», sin brincos en BRAZO y JUNTAS).

#### Lo que no salió y queda por revisar

- **La regla sigue moviendo mucho algunas señas**: en total, tanto como en la ronda 2 (50 glosas con más de 10 cm en cuadros con choque). Mejoraron las aprobadas, POR-FAVOR y PAPÁ; empeoró **AYUDAR** (34 cm, y sus manos ya no se tocan) y TAXI.
- **POR-FAVOR** se toca todo el tiempo, pero no pude comprobar si quedan lado a lado: su clip es de la sesión reservada para la prueba final y no lo analicé por dentro. En el caso de prueba JUNTAS (palmas que se miran con los pulgares cruzados) quedan una delante de la otra.
- **Brincos**: 7 glosas (R) y 11 (P), ninguna aprobada; DERECHA tiene uno de 15 cm al entrar al clip.
- **Preparar una glosa tarda el doble que en la ronda 2** (hasta 1.6 s en node): en un teléfono lento puede trabarse al llegar a DEPORTE o CONSTRUIR. Habría que prepararlas en un Worker o con anticipación.
- **Escalonar** casi no se nota (0.06 s) y solo pasa en las transiciones; los cruces dentro de la seña (BRAZO, ABRAZAR) los resuelve la regla, no escalonando.
- **DEPORTE** en P queda con las manos 14 mm una dentro de la otra en un instante.

### Parte 5 · Ronda 3: el que se mueve es el que se aparta (revisión de la integrante, 2026-12-08)

La integrante revisó la ronda 2 (Parte 4) a ojo con la vista previa (`animaciones_prioridad.json`: los clips del canal y la prioridad nueva). Dijo:

- **BRAZO**: «ya no se cruza, solo como que se atora al momento de terminar de hacer la seña y tiene que hacer una pausa antes de bajarlas; se podría confundir eso con que es parte de la seña».
- **CONSTRUIR**: «sigue como muy trabado y solo al final medio hace la seña, sigue prácticamente igual que sin límites».
- **AYUDAR**: «sigue igual, literalmente igual, no hace mucho la ronda 2».
- Sin cambio y casi todo por el clip: MAYO, TRACTOR, APRENDER, TAXI, PAPÁ. CARPINTERO va a tener un clip nuevo (de otro canal, ya autorizado; como sus señas son venezolanas, solo se usa ese video: ver «El canal nuevo», abajo).
- Aprobadas: POR-FAVOR («ya está perfecto»), ABRAZAR («ya se ve bien»), ACTOR («ya súper bien»), TÍA, HOLA y el deletreo, CABEZA.

«Ronda 2» es lo que ella vio: lo que la Parte 4 llama rondas 2 y 3 (8ad28ad). «Ronda 3 entregada» es la primera versión de esta parte, antes de la revisión de dos revisores. Cada cifra dice **ronda 2 → ahora**; R = la vista previa que ella revisa (`animaciones_prioridad.json`, 279 glosas), P = la publicada (`modelos/animaciones.json`, 263). A 60 cuadros por segundo en la línea reposo → glosa → reposo.

#### Diagnóstico

**BRAZO** (R; el clip es del canal). Al terminar, la mano derecha baja por detrás del antebrazo izquierdo: en el clip pasa 2 a 3 cm por detrás de él, a la misma altura. El antebrazo izquierdo está quieto en la seña (el clip lo mueve a 0.1 m/s o menos).

- En la ronda 2, entre dos brazos que se tocan siempre se apartaba **el de adelante**, aunque estuviera quieto. Aquí era el izquierdo: en el último medio segundo salía hasta **11 cm** hacia adelante, a 0.6–1.1 m/s (el clip lo pide a 0.1 m/s), y regresaba a su lugar a 0.6 m/s. Ese es el freno de velocidad de la corrección: lo que la regla movió se quita poco a poco. Como pasaba cuando la seña ya casi no se movía, el regreso del antebrazo se veía como un movimiento más de la seña.
- La pausa, medida como el tiempo en que las dos manos que regresan quedan quietas a la vez (a menos de 0.08 m/s), era corta: 0.05 s (N17: 0.07 s). De eso, 0.03 s son cuadros quietos del propio clip y 0.02 s el escalonado del regreso (la izquierda baja 0.06 s después de la derecha). No había ninguna mano detenida en la superficie.
- O sea, lo que se veía como «se atora y hace una pausa» era el antebrazo izquierdo que salía, regresaba y, justo después, el instante quieto antes de bajar.

**CONSTRUIR** (R; el clip es del canal). La regla casi no hace nada: en la ronda 2 solo mueve las muñecas 5 a 15 mm, entre 2.4 y 2.6 s. Fuera de eso, lo dibujado es idéntico a N17, el avatar sin límites. Lo trabado viene del clip: de 0.8 a 2.3 s las dos manos están casi quietas (a 0.02–0.2 m/s) y separadas de 10 a 24 cm (en los puntos de MediaPipe la mano más cercana a la otra está a 9–24 cm). Solo entre 2.4 y 2.7 s la derecha sube y se pone encima de la izquierda, una vez. La seña de apilar las manos alternándose no está en esos datos. En la publicada (P) CONSTRUIR es otro clip (ITESO), donde la mano izquierda pasa al otro lado y MediaPipe la mete 4 a 8 cm en la panza.

**AYUDAR** (R; el clip es del canal). El brazo izquierdo no está en los datos: MediaPipe no lo vio en ninguno de los 55 cuadros, así que cuelga en el reposo todo el clip y solo se mueve la mano derecha. No hay palma sobre la cual poner el puño, y por eso la regla no tiene nada que hacer: «literalmente igual». En la publicada (P) AYUDAR es el clip de ITESO, con las dos manos. Ahí el puño se mete en la palma 2 a 10 cm en los datos, y la ronda 2 fallaba así:

- Dos manos que se tocan entre sí se separaban las dos, la mitad cada una, en la dirección **de muñeca a muñeca**. Era pensada para las palmas que se tocan de lado (POR-FAVOR). Con un puño sobre la palma, las muñecas quedan una al lado de la otra: el puño se resbalaba de lado.
- Donde así no alcanzaban 8 cm, se resolvía con el de adelante: la muñeca derecha se apartaba hasta 17 cm. Se tocaban en 13 de 78 cuadros.

**Manos que se apilan alternándose** (un clip de prueba: dos puños, el de abajo sube por donde está el de arriba). Pasaba lo mismo: la mano que subía se quedaba hasta 10 cm por debajo de donde la pone el clip, detenida por la otra («trabada»), y luego pasaba. Esto no quedó resuelto (ver abajo).

#### Qué cambió (en general, sin excepciones por glosa)

Todo en `web/colision.js`, más dos funciones chicas en `web/avatar.js` (guardar y restaurar el plan de la mano, ver el punto 3).

1. **El que se mueve es el que se aparta** (`CEDE`, `probarCede`). Primero se resuelve como antes, con el de adelante apartándose. Luego se buscan los instantes de cada grupo de contacto donde ese brazo se movería más de 5 cm aunque en el clip está casi quieto (menos de 0.15 m/s), mientras el de atrás sí se mueve (al menos el doble de rápido más 0.1 m/s). En esos instantes, y 0.2 s antes y después, se resuelve otra vez con el de atrás apartándose:
   - el de atrás pasa por detrás, por su lado de cada pareja de piezas;
   - puede ir hacia atrás, pero si ahí está el cuerpo, la regla no lo deja entrar.

   Se queda solo si así el brazo quieto se mueve mucho menos (60 % o menos) y el grupo no queda peor (punto 3). Si se queda, las manos se planean otra vez con ese antebrazo y se resuelve una última vez; si así queda peor, se vuelve **exactamente** a lo de antes.
2. **Dos manos que se tocan entre sí** (las que la regla separa «la mitad cada una», `direccionLateral`):
   - la dirección ya no es siempre de muñeca a muñeca: en cada grupo se prueba también la normal de cada palma, de centro a centro de las manos, arriba-abajo y de lado (en los dos sentidos), y se queda la que en todo el grupo pide separarlas menos, si pide claramente menos (75 % o menos) que la de antes. Un puño sobre la palma se separa hacia arriba.
   - Adelante-atrás solo si una mano pasa junto a la otra (se mueven una respecto a la otra a más de 0.2 m/s) y así pide menos de la mitad. Si no, nunca, porque una mano quedaría detrás de la otra (lo que no quería en POR-FAVOR).
   - Si una mano se mueve en el clip y la otra casi no, la que se mueve se aparta el 85 % y la quieta el 15 %.
   - Donde la dirección cambió, lo que se separan cambia a lo más 0.6 m/s de un cuadro al siguiente, sin temblar.
   - Si con la dirección nueva las manos todavía quedan metidas una en otra (CIEGO en la publicada quedaba con 17 mm), ese grupo vuelve a la de antes.
   - No se usa si el grupo empieza en el primer cuadro del clip **o llega al último** (revisión: antes solo al empezar). Ahí el clip se une con la transición de entrada o con el regreso, que se resuelven como antes: en CONTAR la mano brincaba 33 cm al entrar al clip, y en CIEGO el codo derecho brincaba 43 mm y la mano giraba 15° en el primer cuadro del regreso. Ni en las transiciones.
   - Se queda solo si el grupo no queda peor (punto 3).
3. **Si empeora, exactamente como antes** (revisión de dos revisores). Lo nuevo de los puntos 1 y 2 se compara con como antes con la misma regla, en cada grupo (`peorQue`) y en toda la seña (`peorEnClip`). En este orden:
   1. es peor si quedan más instantes sin resolver o si hay un brinco nuevo: el codo, lo que la regla mueve la muñeca o el giro de la mano van más rápido que antes y que lo permitido (1.5 m/s, 0.6 m/s y 360°/s), más un margen;
   2. es mejor si quita instantes sin resolver o un brinco grande que ya había (más de 3 veces lo permitido, y baja a la mitad o menos). Así entra DEPORTE de la publicada, donde la muñeca brincaba 56 mm y las manos quedaban 14 mm una dentro de la otra;
   3. si no, es peor si se pierde contacto (medido con la mano fina, como se dibuja), si lo más que se aparta una muñeca crece o si crece **lo que se nota**: lo que se aparta un brazo mientras está quieto en el clip cuenta entero, y mientras se mueve, la mitad. Así, en BRAZO apartar la mano que baja en vez del antebrazo quieto conviene; en ARETE de la ronda 3, apartar la mano derecha 11 cm para que la izquierda se apartara 4 cm menos no convenía (con la versión final ARETE sí cambia, pero para bien: el brazo izquierdo, quieto, ya no se mueve nada, y la mano derecha se aparta 9 a 10 cm).

   Si lo nuevo se usó en algún momento al resolver una seña, la seña se resuelve también como antes, desde el mismo plan de la mano, y se queda la que no empeora. Si no conviene, el resultado es **idéntico** al de la ronda 2 (se comprobó con la huella de lo dibujado en todas las glosas que no cambian). Antes de la revisión, «si no, como antes» no era cierto: la vuelta atrás volvía a planear la mano partiendo de la mano ya planeada, y CARPINTERO cambiaba (132 → 51 mm, contacto 23 → 16 cuadros) aunque no se quedara. Ahora el plan de la mano se guarda y se restaura (`guardarPlan` y `restaurarPlan`, que da `avatar.js`).
4. **Las transiciones y el regreso al reposo** no se tocaron (los puntos 1 y 2 no se usan en ellas: ahí está el escalonado).

Lo que se probó y no se quedó:
- elegir quién va adelante por lo que obliga a mover (en BRAZO, con la derecha adelante la mano tenía que salir 15 a 22 cm; el doble de tiempo y casi nunca cambiaba);
- dejar lo que la regla movió hasta el final del clip para que lo quite el regreso (en BRAZO el antebrazo izquierdo llegaba a 15 cm y se quedaba quieto así);
- acercar la mano que se aparta hasta que vuelva a tocar (bajaba el contacto en BRAZO de 61 a 9 cuadros);
- (revisión) decidir lo nuevo grupo por grupo y vuelta por vuelta, sin comparar toda la seña: una decisión que cambiaba después de volver a planear la mano dejaba la mano planeada para otro antebrazo (PAPÁ: un giro de 26° en un cuadro);
- (revisión) que la suma de lo que se apartan las dos muñecas no crezca, sin distinguir el brazo quieto del que se mueve: rechazaba BRAZO, que es justo lo que pidió la integrante.

#### La revisión de dos revisores (y qué se hizo)

Dos revisores independientes midieron la ronda 3 tal como se entregó, con su propio medidor (sin `colision.js`) y con copias con errores puestos a propósito. Lo que encontraron y qué se hizo:

- **AYUDAR y CONSTRUIR de la vista previa no cambian nada** (0.00 mm en todos los cuadros). Es cierto y no se arregla en esta rama: en AYUDAR (`canal-B/hBnD2ff2gcE/05`) MediaPipe no vio la mano izquierda en ninguno de los 55 cuadros; en CONSTRUIR (`canal-B/-xWV7RdmP9I/05`) las manos casi no se mueven de 0.7 a 2 s y están separadas de 7 a 24 cm. Hay que decírselo a la integrante antes de que vuelva a revisarlas: se arreglan con otro clip (para AYUDAR, el de ITESO trae las dos manos) o con una grabación propia.
- **CIEGO brincaba al empezar el regreso** (codo 43 mm, mano 15°), y BIBLIOTECA, TENEDOR, PIES y DEPORTE tenían brincos nuevos; TAMAULIPAS, ARREGLAR, BANDERA, ARETE, BORRAR, CASA, COCINAR, LEER y SUPERMERCADO se apartaban más con un brazo. Era real: la dirección nueva de las manos no tenía la guarda «si empeora, como antes». Ahora la tiene (punto 3 de arriba) y no se usa en grupos que llegan al último cuadro. Todas esas glosas quedan como en la ronda 2, salvo ARREGLAR y COCINAR de la publicada, que ahora mejoran (abajo).
- **No había ninguna prueba de CEDE**: la prueba de BRAZO hecha a mano pasaba por el reparto 85/15, no por CEDE. Era real. Ahora hay una prueba con BRAZO de verdad (falla sin CEDE y con la dirección de CEDE al revés). El clip hecho a mano tiene las manos tocándose hasta el último cuadro, y ahí la dirección nueva ya no se usa: su premisa quedó como prueba pendiente (`todo`), y en su lugar prueba que el regreso no brinque.
- **La vuelta atrás de CEDE no era exacta** (CARPINTERO cambiaba aunque no se quedara). Era real; ahora se restaura el plan de la mano y CARPINTERO es idéntica a la ronda 2.
- **La medida de «pausa» no veía el síntoma de BRAZO**. Era cierto: ahora también se mide lo que se mueve la corrección mientras el clip está quieto en el último medio segundo («se atora»), por brazo.
- **La desviación se reportaba con el máximo de los dos brazos** y así ARETE parecía mejorar. Ahora se reporta por brazo (abajo).
- **BRAZO: la mano derecha pasa 11 cm más atrás y vuelve 8 cm hacia adelante en el último cuarto de segundo.** Es cierto y sigue igual: es lo que hace la mano que se aparta. Si se ve raro, se puede limitar cuánto se va hacia atrás; queda para la revisión a ojo. El propio clip tiene un tramo de 0.25 s en que ninguna muñeca pasa de 0.15 m/s (también en N17).
- **AYUDAR de la publicada: el puño flota sobre la palma.** Es cierto. Con la guarda nueva AYUDAR de la publicada queda como en la ronda 2, porque con la dirección nueva lo que la regla mueve la muñeca cambiaba a 1.8 m/s. La prueba que pedía «mejor que la ronda 2» quedó pendiente.
- **BRAZO → AYUDAR en una frase**: la mano izquierda salta 19 cm al empezar la transición. Ya pasaba en la ronda 2: viene de que el AYUDAR del canal no trae mano izquierda. Queda en pendientes.
- **Pruebas y documentos**: faltaban TÍA, CABEZA y el deletreo en la prueba de las aprobadas, una prueba de los bordes con todas las glosas, una de CONTAR (la excepción del primer cuadro), y un «Repetir» con datos de verdad; ya están. La prueba «la estirada» estaba marcada como pendiente pero pasaba desde la ronda 2: se quitó la marca. En REPARTO había cifras viejas y en esta parte una pausa de 0.05 s donde ya era 0.02 s; se corrigieron.
- **El canal nuevo** (el de CARPINTERO): ver abajo.

#### Números

Medido sin navegador, en la misma máquina, con `medir_cruces.mjs`, `medir_desviacion.mjs`, `medir_mano.mjs` y `medir_linea.mjs`, y con un script de la revisión que mide por glosa y por brazo: lo que se atraviesa, el contacto, lo que la regla aparta cada muñeca en el clip, los brincos (un paso de más de 12 mm o 12° que es más de 3 veces sus vecinos), los bordes con la entrada y el regreso, la pausa al final y lo que se mueve la corrección con el clip quieto al terminar. Cada cifra dice **ronda 2 → ahora**; entre paréntesis, lo que daba la ronda 3 tal como se entregó.

**BRAZO al terminar** (R, el último medio segundo del clip):

| | ronda 2 | ahora |
|---|---|---|
| Lo más que la regla aparta el antebrazo izquierdo | 112 mm | **0 mm** |
| Lo más que la regla aparta la mano derecha (la que baja) | 0 | 96 mm |
| Lo que se mueve la corrección mientras el clip está quieto (izquierda / derecha) | 226 / 0 mm | **0 / 17 mm** |
| Rapidez de la muñeca izquierda dibujada (el clip: 0.1 m/s) | hasta 1.09 m/s | **0.10 m/s** |
| Las dos manos quietas antes de regresar | 0.05 s | 0.02 s |
| Contacto conservado | 61 de 87 | 66 de 87 |
| Algo atravesado | 0 | 0 |

**En toda la animación** (ronda 2 → ahora; entre paréntesis, la ronda 3 entregada):

| | R | P |
|---|---|---|
| Glosas que cambian | 10 de 279 (33) | 11 de 263 (28) |
| Glosas con algo atravesado más de 3 mm | 0 → **0** (lo más, 2.1 mm) | 1 → **0** (DEPORTE tenía 14 mm; ahora lo más, 1.4 mm) |
| Contacto conservado | 41.9 % → **45.3 %** (47.4 %) | 38.9 % → **41.8 %** (42.3 %) |
| Glosas con algún brinco | 10 → 10, los mismos (9, con 3 nuevos) | 11 → 10 (8, con 3 nuevos) |
| Brincos nuevos | ninguno | DEPORTE: el codo 12 mm a los 3.07 s, en lugar del codo 30 mm y la muñeca 56 mm de la ronda 2 |
| Bordes con la entrada o el regreso con más de 8 mm u 8° de exceso | 4 → 4, los mismos (5: CIEGO) | 2 → 2, los mismos |
| Glosas con más de 10 cm de desviación | 44 → 38 (37) | 50 → 46 (44) |
| Pausa del avatar al terminar (lo más) | 0.08 → 0.08 s | 0.07 → 0.07 s |
| Desviación con choque, p95 / lo más | 141 / 412 → 130 / 412 mm (124 / 436) | 182 / 593 → 175 / 593 mm (182 / 593) |
| Desviación cerca de un choque, p95 / lo más | 43 / 298 → 36 / 298 mm (29 / 325) | 68 / 416 → 42 / 416 mm (55 / 416) |
| Desviación lejos de un choque, lo más | 100 → 100 mm (173) | 120 → 120 mm (275) |
| Largos de hueso | fijos | fijos |
| Brazos con giros imposibles (toda la línea / clip) | 39 / 22 → 38 / 21 (40 / 23) | 42 / 23 → 42 / 23 |
| Giro que recorre más de 180° | 5 → 5 | 1 → 1 |
| Reposo; pasar a otra glosa a media seña (`medir_linea.mjs`) | idéntico; 16.5 mm y 4.8° en un cuadro, como antes | idéntico; 10.3 mm y 4.8° |

**Las glosas que cambian** (lo más que la regla aparta cada muñeca en el clip, izquierda / derecha, mm; contacto conservado; ronda 2 → ahora). En todas, lo más que se aparta una muñeca baja o queda igual, salvo DEPORTE de la publicada (sube 37 mm, pero deja de atravesarse y de brincar):

| Glosa | Muñecas | Contacto | Nota |
|---|---|---|---|
| BRAZO (R) | 112/34 → 45/96 | 61/87 → 66/87 | CEDE: se aparta la mano que baja |
| METRO (R) | 325/165 → 12/200 | 0/20 → 4/20 | CEDE; la mano derecha queda hasta 18 cm detrás de su camino (antes 15) |
| ARETE (R, P) | 305/7 → 0/94 · 305/5 → 0/104 | 3/11 → 5/13 · 2/11 → 5/14 | CEDE: el brazo izquierdo, quieto, ya no se mueve |
| PAPÁ (R) | 158/40 → 92/76 | 20/88 → 59/87 | lo que se mueve la corrección con el clip quieto al terminar, 249 → 35 mm. En P queda como en la ronda 2 |
| ESPOSO (R, P) | 134/36 → 58/58 | 7/27 → 18/28 | manos de lado |
| AÑO (R) | 131/37 → 65/65 | 9/27 → 16/27 | la derecha queda hasta 5 cm detrás de su camino (antes 6 mm) |
| GUANTE (R, P) | 35/169 → 48/48 | 28/64 → 33/58 | |
| LIMPIAR (R) | 61/39 → 55/54 | 15/40 → 26/43 | |
| ADULTO (R, P) | 197/35 → 197/6 | 1/16 → 5/16 | |
| ARREGLAR (P) | 35/174 → 52/52 | 3/36 → 16/37 | se quita el brinco del codo de 28 mm |
| COCINAR (P) | 39/280 → 74/81 | 13/74 → 32/73 | la izquierda se aparta 35 mm más |
| DEPORTE (P) | 310/421 → 200/458 | 12/62 → 20/62 | ya no se atraviesa (14 mm) |
| DERECHA (P) | 236/136 → 236/68 | 16/58 → 20/57 | lo que se mueve la corrección izquierda con el clip quieto, 6 → 31 mm |
| AZUL, BLANCO, CAFE (P); DEPORTE (R) | cambios de menos de 1 cm | | |

**Letras**: el deletreo no pasa por la regla (prueba nueva: nada se corrige y nada brinca en HOLA), y las frases con letras de `medir_linea.mjs` dan los mismos giros que antes.

**Lo que se mueve la corrección con el clip quieto al terminar** (el síntoma de BRAZO, medido como pidió un revisor): baja en BRAZO (226 → 0 mm el brazo quieto), PAPÁ (249 → 35) y METRO (64 → 19); sube solo en DERECHA de la publicada (6 → 31 mm, la mano izquierda). En la ronda 3 entregada subía en CIEGO (219 → 304), TENEDOR, TAMAULIPAS, BAJO, PIES, BIBLIOTECA y DERECHA; ahora todas esas quedan como en la ronda 2.

**La pausa al final** (todas las glosas): las manos que regresan quedan quietas más de 0.15 s solo por cuadros quietos del propio clip; lo que pone el avatar es a lo más 0.08 s en R y 0.07 s en P, igual que en la ronda 2. En METRO ahora las manos quedan quietas 0.53 s al terminar: 0.47 s son del propio clip (antes no se notaban porque el brazo izquierdo, que la regla había apartado, seguía regresando) y 0.07 s del avatar. En N17 ya había 0.73 s quietos ahí.

**Tiempo de preparar** (40 glosas de R, las tres versiones intercaladas en el mismo proceso, con la máquina cargada): mediana 980 ms (ronda 2) → 1,032 ms (ahora; ronda 3 entregada: 1,354 ms); total 90 → 102 s (13 % más; ronda 3 entregada: 127 s). Lo que más tarda es que una seña que usa lo nuevo se resuelve dos veces.

**Por glosa de la revisión** (R | P; cruce más hondo en mm, contacto conservado, lo más que la regla aparta cada muñeca en el clip (izquierda/derecha, mm), brincos; ronda 2 → ahora, y la ronda 3 entregada si era distinta):

| Glosa | R | P |
|---|---|---|
| BRAZO | 0 → 0; 61/87 → 66/87; 112/34 → 45/96; 0 → 0 (igual que la ronda 3) | igual (0; 2/2; 11/4; 0) |
| CONSTRUIR | igual (0; 14/15; 22/18; 0): el clip | igual (0; 1/15; 236/274; 0) |
| AYUDAR | igual (0; sin contacto en los datos; 9/0; 0): falta la mano izquierda | igual (0; 13/78; 39/171; 0) (ronda 3: 22/79; 74/133) |
| MAYO | igual (0; 13/90; 289/0) | igual (0; 15/90; 289/0) |
| TRACTOR | igual (0; 9/74; 402/282) | igual (0; 19/75; 330/284) |
| APRENDER | igual (0; sin contacto; 9/0; el clip termina con 2.3 s quieto) | igual (0; 4/53; 409/109) |
| TAXI | igual (0; 7/109; 71/229; los 2 brincos de la mano de siempre) | igual (0; 22/109; 71/251) |
| PAPÁ | 0 → 0; 20/88 → 59/87; 158/40 → 92/76; 0 → 0 (igual que la ronda 3) | igual (0; 54/89; 124/44) (ronda 3: 59/87; 92/76) |
| CARPINTERO (no se ajusta; va a tener clip nuevo) | igual (0; 23/103; 132/0) (ronda 3: 16/102; 51/0, por la vuelta atrás inexacta) | igual (0; 8/8; 14/86) |
| POR-FAVOR | igual (0; 58/58; 37/38) | igual (0; 58/58; 37/38) |
| ABRAZAR | igual (0; 0/7; 72/183) | igual (0; sin contacto; 0) |
| ACTOR | igual (0; 0/63; 28/28) | igual (0; 0/63; 28/28) |
| TÍA | igual (0; sin contacto; 9/0) | igual (0; 0/9; 81/96) |
| HOLA y el deletreo | igual (0 mm) | igual (0 mm) |
| CABEZA | igual (0; sin contacto; 9/0) | igual (0; sin contacto; 0) |

«Igual» quiere decir que lo dibujado es idéntico a la ronda 2 (la misma huella de codos, muñecas y manos en todos los cuadros).

#### Pruebas

`tests/web/cruces.test.mjs`. Con los datos de verdad (`LSM_ANIMACIONES`) se corren en las dos animaciones; las que dependen de un clip se omiten si la glosa viene de otro.
- **al terminar con las manos juntas hasta el último cuadro, el regreso sale sin brinco ni pausa del avatar y nada entra** (clip hecho a mano). Y su premisa anterior, que el antebrazo quieto no se aparte, quedó **pendiente** (`todo`): ahí la dirección nueva no se usa.
- con los datos de verdad, **BRAZO de la vista previa**: el antebrazo izquierdo se aparta 3 cm o menos en el último medio segundo, lo que se mueve la corrección con el clip quieto suma 2 cm o menos en el antebrazo izquierdo y 4 cm o menos en la mano derecha (ronda 2: 226 mm y 0), no hay pausa del avatar y nada entra. Falla con la ronda 2 (112 mm), sin CEDE y con la dirección de CEDE al revés.
- con los datos de verdad, **en todas las glosas, los bordes con la entrada y el regreso**: ningún paso del codo, la muñeca o la mano excede a sus vecinos más de 8 mm u 8°, salvo los que ya había en la ronda 2 (TAXI, ESPOSA, CINE, TREN y BUENAS-TARDES), que no pueden empeorar. Falla con la ronda 3 entregada (CIEGO). Recorre las 279 (o 263) glosas: tarda unos 5 minutos por animación con la máquina cargada.
- con los datos de verdad, **las aprobadas no cambian**: POR-FAVOR, ABRAZAR, ACTOR, TÍA, CABEZA y AYUDAR, con la desviación a lo más 2 mm más que en la ronda 2 y al menos el mismo contacto; y **el deletreo** (HOLA) no pasa por la regla y no brinca.
- con los datos de verdad, **CONTAR** (las manos se tocan desde el primer cuadro): al entrar al clip nada brinca ni se atraviesa a 120 cuadros/s. Falla si se quita la excepción del primer cuadro.
- con los datos de verdad, **«Repetir» a media seña en CIEGO y BRAZO**: ni la muñeca ni el codo brincan más de 1 mm, ni la mano más de 1°.
- con los datos de verdad, **ADULTO** (dos manos que se tocan de lado y una casi quieta): la quieta se aparta 15 mm o menos (ronda 2: 35 mm). Falla con el reparto 85/15 al revés (32 mm).
- **pendientes** (`todo`): apilar las manos alternándose (igual que antes) y el puño apoyado sobre la palma de AYUDAR.
Se comprobó que las pruebas nuevas atrapan los errores que los revisores pusieron a propósito, con copias del código (las pruebas con datos de verdad, en las dos animaciones):
- **sin CEDE** y **con la dirección de CEDE al revés**: falla la de BRAZO (antes de la revisión pasaban todas);
- **sin la excepción del primer cuadro**: falla la de CONTAR, en las dos animaciones;
- **con el reparto 85/15 al revés**: falla la de ADULTO, en las dos (antes solo fallaba una prueba hecha a mano);
- **la ronda 2**: fallan las de BRAZO y ADULTO, y en la publicada la de las glosas difíciles (DEPORTE, 14 mm);
- **la ronda 3 entregada**: fallan la de «Repetir» (CIEGO, la mano gira 3° al 90 % del clip) y la de los bordes (CIEGO).

#### Lo que no salió y queda por revisar

- **CONSTRUIR y AYUDAR de la vista previa no cambian**, porque lo que falla es el clip: en CONSTRUIR las manos casi no se mueven 1.5 s y casi no se tocan; en AYUDAR falta la mano izquierda. Esta parte no toca datos: hace falta otro clip (para AYUDAR, el de ITESO trae las dos manos) o una grabación propia.
- **El puño sobre la palma** (AYUDAR de la publicada) queda como en la ronda 2: con la dirección nueva se tocaban más (22 de 79 cuadros), pero el puño quedaba flotando 5 cm en lo más alto y lo que la regla mueve la muñeca cambiaba a 1.8 m/s. Mantener el contacto pediría una regla que acerque, no solo una que separe.
- **Manos que se tocan hasta el último cuadro**: ahí la dirección nueva y el reparto 85/15 ya no se usan, para que el regreso no brinque. Si una de ellas está quieta, se aparta como en la ronda 2 (en el clip hecho a mano, 98 mm al terminar). El reparto 85/15 sí queda en ADULTO y LIMPIAR (vista previa) y en ADULTO, BLANCO y CAFE (publicada).
- **Las manos que se apilan alternándose siguen trabadas** cuando se tocan desde el primer cuadro (la prueba sigue pendiente). La raíz es que la transición de entrada se resuelve como antes y no llega a la corrección nueva del primer cuadro; quitar la excepción del primer cuadro hacía brincar CONTAR 33 cm.
- **BRAZO**: la mano derecha pasa hasta 11 cm más atrás que en el clip y, en el último cuarto de segundo, vuelve unos 8 cm hacia adelante. Si a ojo se ve raro, se puede limitar cuánto se va hacia atrás la que se aparta. El clip mismo tiene 0.25 s casi quietos antes de que baje la mano derecha (también en N17): si la «pausa» que vio la integrante es eso, se arregla cortando el clip de otra forma (datos).
- **En una frase**, BRAZO → AYUDAR (vista previa): la mano izquierda salta 19 cm al empezar la transición entre las dos. Ya pasaba en la ronda 2 y viene de que el AYUDAR del canal no trae mano izquierda: se arregla con el mismo cambio de clip.
- **CEDE solo tiene prueba con datos de verdad** (BRAZO de la vista previa, que no está en el repo). No se logró un clip hecho a mano donde convenga apartar el brazo de atrás: en los que se probaron, la mano que pasa por detrás chocaba con el cuerpo o con el otro antebrazo y quedaban instantes sin resolver, y la regla se quedaba con lo de antes.
- **Un brazo se aparta más a cambio de que el otro se aparte mucho menos** en varias de las que cambian: ARETE (la mano derecha 9 a 10 cm; el brazo izquierdo, quieto, ya no se mueve), METRO (la derecha 165 → 200 mm), COCINAR de la publicada (la izquierda 39 → 74 mm; la derecha 280 → 81) y ARREGLAR de la publicada (la izquierda 35 → 52; la derecha 174 → 52). En AÑO y METRO una mano queda más detrás de su camino (hasta 5 cm y 18 cm). Revisar a ojo que no se vean trabadas.
- **Preparar una glosa** que usa lo nuevo la resuelve dos veces (con lo nuevo y como antes), para poder elegir.

#### El canal nuevo (CARPINTERO)

CARPINTERO va a tener un clip de otro canal de enseñanza de señas. Ya hay autorización de ese canal, pero sus señas son venezolanas y pueden ser distintas de las de LSM, así que **solo se va a usar ese video, no el canal entero**. En esta rama no entra nada de ese canal (ni datos ni su nombre). Cuando entre el clip, hay que anotar en `docs/DATOS.md` la autorización, que solo se usa ese video y por qué, y que se revisó que la seña coincide con la de LSM.

### Parte 6 · Ronda 4: lecturas de dedos que van y regresan, manos que se tocan (revisión de la integrante, 2026-12-08)

La integrante revisó la ronda 3 con la vista previa (`animaciones_ronda3.json`: AYUDAR y CONSTRUIR con los clips de ITESO, PAPÁ con la repetición 16 y CARPINTERO con el clip del canal nuevo). Dijo:

- **LIMPIAR**: «ya se ve mejor, pero pierde la configuración de la L a la mitad de la seña». Y la idea: «en todas las señas, como se empieza la configuración de los dedos, se termina; si la lee bien al inicio, que se quede con esa mientras hace los movimientos (excepto algo femenino, porque ahí cambia)».
- **TÍA**: «se confunde en los dedos y los cambia a la mitad de la seña».
- **METRO**: «se confunde en sus manos y las voltea sin razón, nada grave».
- **CARPINTERO**: «no sigue el movimiento como de cortar»; **ESPOSO**: «se tendría que agarrar la mano; lo intenta pero no se tocan ni se agarran».
- **CONSTRUIR** (ITESO): «empeoró; antes (ronda 1) medio la tenía bien». **AYUDAR** (ITESO): «ya mejoró».
- Aprobadas: BRAZO («ya déjalo así»), CABEZA («perfecto»), AÑO, GUANTE. ARETE y ADULTO salen de fotos de UAEMex: falla el clip (ADULTO no se hizo con clips del canal; el canal C trae ADULTO). PAPÁ queda para cuando entre el canal nuevo.

Esta parte tuvo dos vueltas: la primera versión y, después de que dos revisores la midieron por su cuenta, la versión corregida. Cada cifra dice **ronda 3 → ahora** (ahora = la versión corregida); R = la vista previa (279 glosas), P = la publicada (`modelos/animaciones.json`, 263). A 60 cuadros por segundo, en la línea reposo → glosa → reposo.

#### Diagnóstico

- **LIMPIAR** (canal). La mano derecha hace la L en los datos (índice estirado, los otros doblados) y, de 1.3 a 1.9 s, MediaPipe la lee abierta: los cuatro dedos estirados. Luego vuelve la L. Varios de esos cuadros salen con confianza alta (0.9 a 1), así que la confianza de la ronda 3 no bastaba; pero 3 de los 10 son poco confiables.
- **TÍA** (canal). El índice izquierdo empieza doblado, se estira a medias de 0.2 a 0.5 s, se dobla otra vez de 0.5 a 0.9 s, se vuelve a estirar a medias de 0.9 a 1.2 s y termina doblado. Como se repite, puede ser parte de la seña o una confusión; no se sabe sin preguntarle. Además, la mano izquierda gira 148° de ida y vuelta en 0.4 s (de 0.9 a 1.1 s, hasta 1,240 °/s), y eso también puede verse como «cambia los dedos». La derecha pasa de puño a índice estirado a los 1.5 s y así se queda: eso parece la parte femenina.
- **METRO** (canal). Dos cosas. (a) Mientras la mano derecha pasa frente a la izquierda (1.4 a 1.9 s), la palma de los datos salta 50–120° por cuadro, hacia un lado y de regreso; el plan del giro la seguía a 720 °/s. (b) En la ronda 3 la mano derecha pasaba **por detrás** de la izquierda (CEDE): para meterse entre el cuerpo y el otro brazo, el antebrazo se torcía y la mano giraba hasta 347 °/s más que en el clip.
- **CARPINTERO** (canal nuevo). **El clip no trae el movimiento de cortar.** La muñeca derecha entra una sola vez, unos 8 cm (de 0.47 a 0.73 s); de 0.73 a 1.07 s su posición respecto a la izquierda casi no cambia (1.5 cm) y luego se separan. No hay vaivén de serrucho. Además el clip dura 1.73 s y el corte que se pidió del video era de 0 a 3 s: hay que volver a cortarlo (es trabajo de datos, no de esta rama).
- **ESPOSO** (UAEMex, fotos). En los datos las manos se meten una en otra 1–4 cm (es el agarre). Lo dibujado ya queda tocándose (a 2 mm) en esos cuadros, pero de lado: para «agarrar», los dedos de una mano tendrían que rodear a la otra, y eso es meterse en ella.
- **AYUDAR** (ITESO). El puño se separaba de la palma y quedaba flotando: se tocaban en 1 de 20 cuadros del clip (R).
- **CONSTRUIR** (ITESO). El clip mete el brazo izquierdo en la panza (el brazo 8 cm, el antebrazo 6 cm) y la mano derecha queda 3–4 cm metida en el antebrazo izquierdo. En la ronda 1 la regla no pasaba de 10 cm y dejaba esos cruces. Desde la ronda 2 nada se atraviesa: el brazo izquierdo sale 20–24 cm hacia adelante y la mano derecha sube hasta 27 cm. Las rondas 2, 3 y 4 dibujan CONSTRUIR igual.

#### La primera versión y lo que encontraron los revisores

La primera versión dejaba en toda la seña la forma de los dedos de los primeros 0.2 s, y solo aceptaba otra si duraba 0.3 s, o 1 s si después volvía la de antes. Los revisores encontraron que así **se borraban formas reales**: con su criterio (un tramo de 0.3 s o más en que la ronda 3 seguía a los datos y la nueva se aparta más de 50°), 43 tramos en 37 glosas de R y 57 en 50 de P. Por ejemplo, la mano plana de CONSTRUIR (1.6 s se dibujaba como garra), el puño de TLAXCALA, la mano abierta de BOCA, el índice de PRIMO, el puño de FAMILIA. Las causas:

1. La duración se contaba solo con los cuadros confiables: el tramo plano de CONSTRUIR abarca 26 cuadros, pero solo 8 son confiables, así que «duraba» 0.53 s.
2. Los primeros 0.2 s son la mano todavía formándose, casi siempre relajada; al final la mano se relaja otra vez. Cualquier forma real entre la entrada y la salida «iba y regresaba».
3. Se reescribían todos los cuadros del tramo, también los que la ronda 3 ya rellenaba bien.

Además: AYUDAR, que estaba aprobada, cambiaba 14 cm en R y 19 cm en P, y una prueba con datos de verdad fallaba en P; las métricas del reporte no veían el borrado (contaban como mejora quitar una forma real a media seña); los documentos decían que CONSTRUIR y TÍA quedaban «idénticas» porque solo se comparaban la muñeca y el codo (la mano de CONSTRUIR cambiaba 106 mm); glosas que nadie revisó cambiaban de 5 a 20 cm; la regla que acerca pegaba todo un episodio aunque las manos se tocaran un solo cuadro; las pruebas nuevas dejaban pasar 12 de 17 errores puestos a propósito; y los dedos se planeaban dos veces por clip.

#### Qué quedó (en general, sin excepciones por glosa)

1. **Solo se cambia una lectura corta de los dedos que va y regresa** (`web/limites.js`, `FORMA_ESTABLE`, `lecturasQueRegresan` y `estabilizarForma`, en `planearDedos`). En los cuadros confiables en que la mano se vio, la seña se parte en corridas de una misma configuración: lo doblado de cada dedo (la suma de sus tres ángulos), el pulgar y lo abierto entre dedos vecinos (otra configuración: un dedo que cambia más de 60°, el pulgar más de 60° o dos dedos que se abren más de 30°). Un hueco entre dos corridas se cambia solo si se cumple todo esto:
   - el hueco dura 0.8 s o menos, **contado por tiempo** (con los cuadros poco confiables de en medio);
   - antes y después está la misma forma (a 0.6 de los umbrales o menos), al menos 0.2 s de cada lado y, entre los dos lados, más tiempo que el hueco;
   - esa forma no es la mano relajada (la de entrar y salir);
   - la forma del hueco no aparece en ningún otro momento de la seña (en dos cuadros confiables o más): **una forma que se repite es parte de la seña** (el índice de TÍA; la mano izquierda de AYUDAR, que se cierra a media subida y otra vez al final);
   - y al menos una cuarta parte de los cuadros del hueco en que se vio la mano son poco confiables: **la confianza ya vio que ahí algo anda mal**. Un hueco todo bien visto es una forma de la seña (el puño de CLASE o de MECANICO).

   En el hueco, cada cuadro que muestra otra forma toma la que va del último cuadro de antes al primero de después (mezclados en el tiempo: no hay escalón ni la mano queda congelada); uno que se le parece queda tal cual. **Fuera de esos huecos, los dedos son exactamente los de la ronda 3.** Así se respeta un cambio que se queda hasta el final (algo femenino), una forma real entre la entrada y la salida, una que se repite o una que dura más de 0.8 s.

   Hoy cambia 7 brazos de 6 glosas en R (LIMPIAR, la derecha; CAMIONETA, las dos; COCHE, HIDALGO y LENGUA-DE-SEÑAS, la derecha) y 2 en P (AZUL, la izquierda, 27°; HIDALGO, la derecha). Las revisé a mano: los cuadros cambiados son lecturas dudosas (dedos que saltan de un cuadro al siguiente, varios con confianza baja) entre dos tramos limpios de la misma forma; la menos clara es LENGUA-DE-SEÑAS, donde el índice se dobla a media seña y podría ser parte de ella. No se usa en la mano que corrige la tabla para señalar ni en las letras.

   **La regla del cuerpo resuelve con los dedos de antes** (`dedosRegla`: `planearDedos` con `regla: true` los deja, en la misma pasada, en las manos en que algo cambió; `paraRegla` en `calcularBrazo`), y se dibujan los nuevos. Lo que se repara al final, los codos, lo que se acerca y lo que se afina entre dos muestras ya va con los dedos que se dibujan (`realDe(f, i, dibujo)`). Así la forma estable no cambia lo que decide la regla: con los dedos nuevos también en la regla, dos cuadros de dedos distintos la hacían elegir otra cosa (TAXI de la publicada brincaba 16 cm en un cuadro).
2. **Manos que se tocan de verdad** (`colision.js`, `ACERCAR`, `acercarManos`). La regla solo separaba. Ahora, en el clip (con la mano fina, como se dibuja):
   - un episodio son las poses seguidas en que las manos (o una mano y el otro antebrazo) quedan a 2 cm o menos, y **se tocan en cuadros del clip que suman al menos 0.1 s** (a 15 cuadros/s, dos cuadros; los instantes de en medio que se agregan para resolver no cuentan). Antes bastaba un cuadro, y una mano que pasa despacio junto a la otra quedaba pegada todo el episodio;
   - solo donde una mano casi no se mueve respecto a la otra (menos de 0.3 m/s: se apoyan, cortan o cepillan despacio; dos manos que pasan una junto a la otra, como en ACTOR, no);
   - si lo resuelto las deja separadas más de 3 mm, se acercan por la normal del contacto hasta 1.5 mm: las dos la mitad o, si una se mueve y la otra casi no, la que se mueve el 85 %; a lo más 4 cm entre las dos;
   - solo si así nada entra en nada: con las piezas con que se resuelve, con la mano fina y con lo que de verdad se dibuja. Si no, la mitad, o nada;
   - lo que se acercan aparece y se quita a lo más a 0.6 m/s, achicando (nunca se extiende a poses que no lo pidieron);
   - nunca en las transiciones.
3. **Hechos pero apagados**:
   - **Sin voltear la mano por una lectura mala** (`coherenciaDeOrientacion`, `COHERENCIA`, `OPCIONES_MANO.orientacionCoherente`). Si la orientación va y regresa más de 60° con sus vecinos (ahora a 1/15 s de cada lado, no «un cuadro», para que no dependa de los cuadros por segundo), baja la confianza de la orientación y el plan toma el giro de los cuadros confiables cercanos. Con los datos de verdad lo medido como volteo en METRO no bajaba (121 → 124°) y metía brincos (CONSTRUIR, TAMAULIPAS). En un clip hecho a mano sí quita el volteo (la prueba lo prende).
   - **El que se mueve pasa por delante si por detrás no puede** (`OPCIONES_CRUCES.delante`, en `probarCede`). No ayuda en METRO (ahí sí se puede pasar por detrás) y, con todo lo demás como quedó, su único efecto medido era AYUDAR de la publicada, que estaba aprobada: cambiaba 18 cm (con él apagado, 2 cm). Se aceptaba en APRENDER, AYUDAR, CONSTRUIR y TAMAULIPAS de P, pero solo cambiaba lo dibujado en AYUDAR.
4. Con `formaEstable`, `orientacionCoherente`, `acercar` y `delante` en `false`, el avatar dibuja **exactamente como el de la ronda 3**: se compara con la huella de lo que dibujaba el código de `5bd537d` en seis clips hechos a mano con dos manos y una frase (`tests/web/fixtures/huella_ronda3.json`, `herramientas/huella_ronda3.mjs`), no consigo mismo.

Lo que se probó y no se quedó (las dos vueltas):
- La forma de los primeros 0.2 s para toda la seña (la primera versión): borraba formas reales (arriba).
- Que la regla del cuerpo resolviera con los dedos estables: brincos nuevos en TAXI (16 cm), COCHE, FUERTE, ARREGLAR y JUGAR de la publicada.
- Para la forma estable, sin exigir cuadros poco confiables en el hueco: también cambiaba el puño de CLASE y de MECANICO, el índice de TÍA a la mitad (empeoraba) y la mano izquierda de AYUDAR (que movía el puño 14 cm). Sin exigir que la forma de antes y la de después se parezcan a 0.6: cambiaba BOTA, TAMAULIPAS, BARCO y SUPERMERCADO, donde la forma de después ya es otra.
- Para CONSTRUIR, que la otra mano acompañe a la que el cuerpo aparta, y ampliar la zona en que «no se sabe quién va adelante»: no cambió nada.
- Para el volteo, bajar la confianza con cualquier salto de más de 480–720 °/s: tocaba el 5 % de los cuadros y cambiaba mucho glosas aprobadas (ABRAZAR 16 cm, AÑO 12 cm).

#### Números

Medido sin navegador con `herramientas/medir_forma.mjs` (la forma de los dedos, los volteos, los brincos, la desviación y el contacto, en lo dibujado y en los datos; con dos medidas nuevas de la revisión: «pegadas cerca» y «forma que no sigue a los datos») y `herramientas/comparar_dibujo.mjs` (cuánto cambia lo dibujado: muñeca, codo y los 21 puntos de cada mano). Lo comprobé además con los guiones de los revisores (otra geometría y otro conteo), que dan casi lo mismo (por ejemplo, 301 → 374 cuadros tocándose en R). La ronda 3 es `5bd537d`.

| | R | P |
|---|---|---|
| Tramos de 0.3 s o más con una forma que la ronda 3 seguía y ahora se borra (criterio de los revisores) | 0 (primera versión: 43 en 37 glosas) | 0 (primera versión: 57 en 50) |
| Brazos en que la forma estable cambia algo | 7 (6 glosas) | 2 |
| Brazos con la forma de los dedos que va y regresa a media seña (más de 60° en 1.2 s o menos) | 177 → 175 (veces 229 → 226) | 208 → 207 (249 → 248) |
| Brazos con un tramo de 0.3 s o más en que la forma no sigue a los datos confiables | 7 → 10 (CAMIONETA, LENGUA-DE-SEÑAS y LIMPIAR: los arreglos a propósito) | 6 → 6 |
| Brazos que cambian de forma del principio al final (en los datos) y se siguen viendo | 96 → 96 de 134 | 77 → 77 de 115 |
| Brazos con volteo (ida y vuelta de más de 60° en 0.4 s) / de más de 90° | 199 → 199 / 114 → 114 | 257 → 258 / 156 → 156 |
| Glosas con algo atravesado más de 3 mm | 0 → **0** (lo más, 2.1 mm, NOSOTROS) | 0 → **0** (lo más, 1.4 mm) |
| Cuadros del clip tocándose donde en el clip se tocan | 298 → **371** de 651 | 277 → **331** de 624 |
| … donde en el clip casi se tocan (1.5 cm o menos) | 44 → **79** de 213 | 33 → **47** de 189 |
| Cuadros pegados donde en el clip están a 0.5–2 cm sin tocarse («pegadas cerca», nueva) | 15 → 51 de 189 | 15 → 26 de 185 |
| Cuadros pegados donde en el clip están a más de 3 cm | 4 → 5 (BAJO, un cuadro) | 10 → 10 |
| Glosas con algún brinco | 8 → 8 (uno nuevo y chico: el codo izquierdo de DEPORTE, 12.5 mm) | 10 → 10 (ninguno nuevo) |
| Glosas con la muñeca a más de 10 cm del clip | 40 → 40 | 46 → 46 |
| Glosas en que lo dibujado cambia algo | 47 de 279 | 43 de 263 |
| Largos de hueso | fijos | fijos |
| Preparar una glosa con su línea (47 glosas de R, intercaladas en el mismo proceso, node) | 15.1 → 16.5 s en total (9 % más); mediana 230 → 229 ms | (no medido) |

- **Lo que más cambia en lo dibujado** (muñeca/codo/puntos de la mano, mm; los puntos incluyen lo que se mueve el brazo): en R, LIMPIAR 55/64/131 (la L que se queda; la muñeca se aparta menos del clip que antes) y DEPORTE 54/55/161 (por acercar; es un clip de ITESO que mete el brazo en el cuerpo y la regla ya movía la muñeca 41 cm; se tocan en un cuadro más); el resto, 20 mm o menos (lo más que acercar mueve cada mano cuando las dos se mueven: ARREGLAR, CIEGO, HACER, REGLA, TAXI, TRACTOR, VENTANA). En P, FEO 34 mm y el resto 20 mm o menos. En la primera versión cambiaban hasta 20 cm (ORDENAR, ARREGLAR, MESA, CENTRO, BOTA).
- **Cambian de dedos (más de 40 mm en los puntos de la mano)**: 6 glosas en R (las cinco de la forma estable y DEPORTE) y 2 en P (HIDALGO y TAXI). En la primera versión, 143 y 162.

**Por glosa de la revisión** (R | P). En cada celda: cuadros tocándose / donde en el clip se tocan (y donde casi); veces que la forma va y regresa (izq./der.); lo más que la mano va y viene en 0.4 s (izq./der., grados); lo más que la muñeca se aparta del clip (izq./der., mm); brincos; y cuánto cambia lo dibujado respecto a la ronda 3 (muñeca/codo/puntos de la mano, mm). En ninguna se atraviesa nada (lo más hondo: −0.3 mm, o sea, separadas).

| Glosa | R | P |
|---|---|---|
| CARPINTERO | toca 1/1 (casi 1/3) igual; dedos 1/0; volteo 27/82; desv 4/4; brincos 0; cambia 0/0/0 | toca 2/2 (casi 1/1) igual; dedos 2/1; volteo 84/78; desv 14/83; brincos 0; cambia 0/0/0 |
| PAPÁ | toca 10 → 11 de 23; dedos 0/0; volteo 62/43; desv 40/104 → 38/104; brincos 0; cambia 17/14/17 | toca 13 → 17 de 22; dedos 1/0; volteo 95/70; desv 124/44; brincos 0; cambia 5/4/6 |
| BRAZO | toca 18 → 19 de 22 (casi 3/7); dedos 0/2; volteo 54/111; desv 45/90; brincos 0; cambia 4/2/4 | toca 1/1; dedos 0/0; volteo 37/53; desv 11/1; brincos 0; cambia 0/0/0 |
| AYUDAR | toca 1 → **8** de 20 (casi 0/1); dedos 2/1; volteo 103/71 → 105/71; desv 7/277 → 17/277; brincos 0; cambia 17/11/17 | toca 5 → **14** de 20; dedos 2/1; volteo 108/94 → 107/94; desv 34/171 igual; brincos 0; cambia 20/18/20 |
| CONSTRUIR | toca 0/3 (casi 1/4); dedos 0/1; volteo 146/93; desv 236/274; brincos 0; cambia 0/0/0 | igual que R |
| TÍA | sin contacto; dedos 1/0; volteo 148/32; desv 9/0; brincos 0; cambia 0/0/0 | toca 0/3 (casi 3 → 7 de 11); dedos 1/1; volteo 102/70; desv 76/96; brincos 0; cambia 10/6/10 |
| CABEZA | todo igual; cambia 0/0/0 | todo igual; cambia 0/0/0 |
| METRO | toca 1/5; dedos 0/1; volteo 30/121; desv 9/200; brincos 0; cambia 0/0/0 | sin contacto; volteo 17/134; desv 0/119; cambia 0/0/0 |
| ARETE | toca 2/4 (casi 2/2); dedos 1/0; volteo 101/44; desv 0/100; cambia 0/0/0 | igual; cambia 0/0/0 |
| AÑO | toca 5/6 (casi 0/2); dedos 0/1; volteo 103/87; desv 65/65; brincos 0; cambia 8/8/8 | sin contacto; cambia 0/0/0 |
| ESPOSO | toca 6/7 (casi 0/1); dedos 2/1; volteo 111/156; desv 57/57; brincos 0; cambia 0/0/0 | igual que R |
| LIMPIAR | toca 6 → **9** de 10 (casi 4/7); dedos 0/2 → 0/1; volteo 86/63 → 87/62; desv 40/43 → 39/39; brincos 0; cambia 55/64/131 | toca 5/8 (otro clip, de UAEMex); dedos 0/1; volteo 78/120; desv 44/80; cambia 0/0/0 |
| GUANTE | toca 11/14 (casi 0/3); dedos 0/1; volteo 25/135; desv 48/48; brincos 0; cambia 0/0/0 | igual que R |
| ADULTO | toca 1/4; dedos 0/1; volteo 66/90; desv 197/6; cambia 0/0/0 | igual que R |
| POR-FAVOR | toca 13/13; volteo 13/9; desv 37/38; cambia 0/0/0 | igual |
| ABRAZAR | toca 0/1; volteo 70/34; desv 71/183; cambia 0/0/0 | casi 0/2; volteo 123/58; cambia 0/0/0 |
| ACTOR | toca 0/16 (pasan una junto a la otra: no se acercan); volteo 31/107; desv 28/28; cambia 9/6/12 | igual que R |
| Deletreo (HOLA) | 0 mm | 0 mm |

En resumen, de las seis quejas **solo LIMPIAR cambia de forma visible**:
- **LIMPIAR**: la L ya no se abre de 1.3 a 1.9 s, y las manos se tocan en 9 de 10 cuadros (antes 6). Al final del clip (2.3 a 2.6 s) el índice se sigue doblando hacia un puño, igual que en la ronda 3: en los datos también, puede ser la mano que se va; preguntarle si le molesta.
- **AYUDAR** queda casi como la aprobó (la muñeca cambia 17 mm en R y 20 en P) y el puño se apoya en más cuadros (R 1 → 8 de 20; P 5 → 14). La palma izquierda se sigue cerrando a media subida, como en la ronda 3: esa forma vuelve al final, así que se trata como parte de la seña.
- **CARPINTERO** queda igual que en la ronda 3: el clip no trae el corte (arriba) y sus manos solo se tocan en un cuadro, menos de lo que pide `ACERCAR.tocaMinimo`. Hace falta volver a cortar el clip (de 0 a 3 s del video).
- **TÍA, METRO, ESPOSO y CONSTRUIR** se dibujan igual que en la ronda 3 (en R, 0 mm en muñeca, codo y mano).
- **Aprobadas**: CABEZA, POR-FAVOR, ABRAZAR, GUANTE, ARETE, ADULTO y el deletreo, 0 mm; BRAZO 4 mm (R) y 0 (P); AÑO 8 mm; ACTOR 9 mm (en la primera versión, BRAZO de P cambiaba 16 mm y GUANTE 7). La forma de los dedos de todas, idéntica a la ronda 3.

#### Pruebas

`tests/web/forma_contacto.test.mjs` (16 pruebas; los clips hechos a mano en `tests/web/clips_ronda4.mjs`). Las de lo nuevo revisan también que con lo de la ronda 3 fallan:
- **forma estable**: una lectura mala de 0.4 s abierta, con dos cuadros raros, no le quita la L (la ronda 3 la abría), y fuera de ella todo queda idéntico a la ronda 3; con `regla`, los dedos para la regla son los de la ronda 3. **Formas reales que no se tocan** (idénticas a la ronda 3): la L entre la mano relajada, el puño o la mano abierta (formarse, seña, relajarse); una forma real con temblor y un cuadro raro; una forma que se repite; una de 1.2 s aunque tenga cuadros raros; la L con cuadros raros entre la mano relajada que llega y la que se va; una lectura entre la L y otra L 45° distinta; una lectura de 0.6 s con solo 0.2 s de L a cada lado; un cambio que se queda hasta el final; una forma bien vista, la mano de la tabla y las letras. En el avatar entero (con su suavizado), la L sobre la palma no se abre, la regla (`contextoCruces` → `calcularBrazo`) ve los dedos de antes y lo dibujado los nuevos, y `mezclarPlan` mezcla también los de la regla.
- **manos que se tocan**: el puño apoyado queda apoyado (90 % o más de los cuadros; ronda 3, 43 %) y la mano que corta se desliza tocando la otra (90 % o más; ronda 3, 57 %), sin meterse; las que nunca se tocan no se pegan; si se tocan menos de `tocaMinimo`, todo queda como en la ronda 3 (con el mínimo de 0.1 s sí se acercan); a 2–2.2 cm (un poco más que `casi`) solo se acercan los cuadros donde bajan a tocarse, y con `casi` de 1.2 cm no se acercan los que quedan a 1.5–1.9 cm; con `maximo` de 3 mm ninguna muñeca se mueve más; en las transiciones no se acerca nada.
- **sin voltear** (con la opción prendida): una lectura que va y regresa 60–80° no voltea la mano dibujada.
- **la huella de la ronda 3**: con todo lo nuevo apagado, lo dibujado es idéntico al del código de `5bd537d` en seis clips de dos manos y una frase; con lo nuevo prendido, AYUDAR, el corte y LIMPIAR sí cambian.
- con los datos de verdad: **lo aprobado casi no cambia**, ahora también los dedos (los 21 puntos de cada mano respecto a su muñeca) y con AÑO, GUANTE y AYUDAR; y **la forma estable no toca** CONSTRUIR, TLAXCALA, BOCA, PRIMO, SAN-LUIS-POTOSI, FAMILIA, CLASE, MAESTRO, ORDENAR, TÍA ni AYUDAR.

Para ver que atrapan errores, puse 15 a propósito, uno por uno, en copias de `web/` (`AVATAR_RAIZ`), sin datos de verdad. **Con 14 falla al menos una prueba**: quitar el mínimo de tiempo tocándose; ignorar `casi`; quitar `maximo`; acercar en las transiciones; que la regla use los dedos estables; quitar la mezcla de `dedosRegla` en `mezclarPlan`; que `avatar.js` ignore `formaEstable`; quitar cualquiera de las seis condiciones de la forma estable (la forma que se repite, los cuadros poco confiables, la mano relajada, que antes y después se parezcan, más de los dos lados que del hueco, `corto`); y mover la holgura de los cruces 0.1 mm (lo atrapa la huella de la ronda 3). **No lo atrapa ninguna**: cambiar `casi` de 2 a 6 cm (en los clips hechos a mano no hay un tramo seguido a 2–6 cm de la otra mano).

Corridas:
- `node --test tests/web/*.test.mjs`: 225 pruebas; pasan 210, fallan 0, se omiten 13 (las de datos de verdad) y 2 pendientes (`todo`, como en la ronda 3).
- `pytest`: pasan 317. `herramientas/revisar.py`: todo en orden.
- Con los datos de verdad (`LSM_ANIMACIONES`; `cruces`, `forma_contacto` y `senalar`): 79 pruebas en cada animación.
  - **vista previa**: pasan 74; fallan 2, y las dos ya fallaban con la ronda 3 y la primera versión: «las aprobadas y AYUDAR no cambian» (su referencia es la de la publicada: AYUDAR se aparta 277 mm, igual que en la ronda 3) y la de la tabla para señalar (el codo de TU a 3.28 m/s en la transición, de las Partes 2 y 3); 3 pendientes.
  - **publicada**: pasan 75, fallan 0 (en la primera versión fallaba AYUDAR: 241 mm), una se omite y 3 pendientes. La de AYUDAR apoyado sigue pendiente: se toca en 34 de 78 cuadros (rondas 2 y 3: 13; pide 80 %).

#### Lo que no salió y queda por revisar

- **CONSTRUIR (ITESO) no se arregló: queda idéntica a la ronda 3.** El clip pide el brazo izquierdo dentro de la panza y la mano derecha dentro del antebrazo izquierdo. Sin cruces, el brazo izquierdo tiene que salir unos 20 cm. Para que se vea como en la ronda 1 habría que dejar cruces (la ronda 1 dejaba hasta 4 cm: el brazo 106 mm dentro del torso) o usar otro clip: es la que más pide cambiar de datos.
- **CARPINTERO**: volver a cortar el clip del canal D (de 0 a 3 s; el de ahora dura 1.73 s y no trae el vaivén). Con el clip de ahora no hay corte que mostrar.
- **METRO no cambió.** El arreglo del volteo está hecho pero apagado (no bajaba lo medido y metía brincos). Pasar por delante no aplica (por detrás sí se puede) y está apagado.
- **TÍA**: preguntarle qué ve. Si es el índice izquierdo que se estira a medias y se dobla, eso se repite y la regla lo trata como parte de la seña; si es el giro de 148° de la mano izquierda de 0.9 a 1.1 s, es otra cosa (el plan del giro). El cambio de la derecha a los 1.5 s es la parte femenina y se respeta.
- **ESPOSO**: no se agarran; los dedos tendrían que rodear la otra mano. Su clip es de fotos de UAEMex; el canal C trae ESPOSO.
- **Revisar a ojo** las otras glosas que cambia la forma estable (CAMIONETA, COCHE, HIDALGO, LENGUA-DE-SEÑAS; en P, AZUL e HIDALGO: ¿eran lecturas malas?) y las que más cambia acercar: DEPORTE (5 cm y un paso del codo de 12.5 mm), BAJO (un cuadro pegado donde en el clip están a 3 cm), TAXI, CIEGO, ARREGLAR, REGLA, VENTANA, TRACTOR, HACER (2 cm); en P, FEO (3.4 cm).
- **«Pegadas cerca» sube** (R 15 → 51 cuadros de 189; P 15 → 26 de 185): es lo que acercar pega donde en el clip las manos están a 0.5–2 cm y se tocan en otros cuadros del episodio. Si a ojo se ven pegadas de más, se puede acercar solo alrededor de los cuadros que se tocan.
- **El contacto se mide con la mano fina, pero la regla resuelve con la gruesa** (que en las orillas de la palma sobra hasta 15 mm). Por eso el contacto sube menos de lo que podría.
- **La prueba de datos de verdad «las aprobadas y AYUDAR no cambian»** falla en la vista previa, pero ya fallaba con la ronda 3 (277 mm): su referencia es la de la publicada, y la vista previa usa el mismo clip de ITESO con otro esqueleto.
- **PAPÁ** casi no cambia (se toca en 11 de 23 cuadros en R, antes 10; 17 de 22 en P, antes 13). Queda para el clip del canal nuevo, como pidió la integrante.

### Parte 7 · Ronda 5: la forma de los dedos se queda como empieza y la mano no se voltea por una racha de lecturas malas (revisión de la integrante, 2026-12-08)

La integrante revisó la ronda 4 con la vista previa (`animaciones_ronda4b.json`). Dijo que «ya se ve muchísimo mejor», pero:

- **FEO**: «igual cambia la configuración de las manos a mitad de la seña. ¿No se supone que le metiste la condición al código del avatar y no solo a la palabra?». Sí era general, pero la ronda 4 solo cambiaba lecturas cortas que van y regresan **con cuadros poco confiables**, y en FEO todos los cuadros salen bien vistos.
- **TÍA**: «estira el dedo índice una vez, luego lo vuelve a meter, como que lo vuelve a intentar sacar, y ya después cambia de seña».
- **METRO**: «la derecha es la que se voltea».
- Su idea, desde la ronda 3: «en todas las señas, como se empieza la configuración de los dedos, se termina; si la lee bien al inicio, con esa se quede mientras hace los movimientos (excepto en algo femenino, porque ahí cambia)».

Cada cifra dice **ronda 4 → ahora**. R = la vista previa (`animaciones_ronda4b.json`, 280 glosas), P = la publicada (`modelos/animaciones.json`, 263). A 60 cuadros por segundo, en la línea reposo → glosa → reposo. La ronda 4 es `36131f5`.

#### Diagnóstico, cuadro por cuadro (R)

- **FEO** (canal B). La mano derecha hace el índice estirado con los otros doblados. De 0.33 a 0.93 s el pulgar pasa de unos 50° a −24° (otra configuración), y a 1.0–1.07 s el índice se dobla a 67–69° en dos cuadros; a 1.2 s vuelve la forma del inicio y así termina. **Todos esos cuadros tienen confianza de 0.96 a 1**, así que la forma estable de la ronda 4 (que pide cuadros poco confiables en el hueco) no los tocaba y la mano los seguía.
- **TÍA** (canal B). El índice izquierdo empieza doblado (175°), se estira a medias de 0.2 a 0.47 s (72–108°), se dobla otra vez de 0.53 a 0.87 s (hasta 200°), se vuelve a estirar a medias de 0.93 a 1.13 s (86–124°) y se dobla; desde 1.4 s la mano izquierda ya no se ve. Confianza de 0.81 a 1 en todos esos cuadros. Como la forma «se repite», la ronda 4 la trataba como parte de la seña. La mano derecha pasa de puño a índice estirado a los 1.53 s y así se queda hasta el final: lo femenino («y ya después cambia de seña»).
- **METRO** (canal B). La palma derecha de los datos salta, de 1.47 a 1.93 s, 123°, 91°, 89°, 55°, 86°, 86° y 51° de un cuadro al siguiente, cada vez hacia un lado distinto (la mano derecha pasa frente a la izquierda). La coherencia de la ronda 4 («va y regresa» con los dos vecinos) solo bajaba la confianza de 3 de esos 7 cuadros (22, 24 y 27): con vecinos que también saltan, el camino de ida y vuelta no se ve. El plan del giro brincaba de 40° a 90° en dos cuadros y la mano dibujada giraba 121° de ida y vuelta en 0.4 s.
- **Por qué la coherencia de la ronda 4 metía brincos** (CONSTRUIR de P, TAMAULIPAS de R; por eso quedó apagada). En CONSTRUIR de P el cuadro 7 trae la palma volteada 171°; la coherencia bajaba el cuadro 6 a 0.12, y el plan copiaba el giro de sus vecinos. Pero el suavizado (el promedio móvil de 3 cuadros de `avatar.js`) ya había mezclado esa lectura en los vecinos. Con esos giros la regla del cuerpo elegía otra solución (empezaba a apartar la mano derecha 5 cuadros más tarde y la soltaba más tarde) y la muñeca derecha brincaba **32 cm en un cuadro**. Probado por partes: con la racha nueva pero el suavizado de antes, el brinco de CONSTRUIR sigue (320 mm); sin mezclar la lectura mala al suavizar, desaparece y las correcciones de la regla quedan idénticas a la ronda 4 desde el cuadro 9. El de TAMAULIPAS (la mano derecha, 28° en un cuadro del regreso) solo se va con las dos cosas juntas.
- **La primera versión de esta ronda** dejaba la coherencia antes de la regla (la racha, y sin mezclar la lectura mala al suavizar). Quitaba esos brincos y bajaba METRO a 57°, pero la regla del cuerpo, con otra mano, elegía otras soluciones en muchas glosas: cambiaba lo dibujado en 120 de 280 glosas de R y 109 de 263 de P. **En METRO el brazo izquierdo quedaba 32 cm lejos de su clip** (antes 1.7 cm), AYUDAR (aprobada) cambiaba 20 cm, FUERTE de P 57 cm, CIEGO de P 34 cm, y salían brincos nuevos (TAXI 11 cm, MESA). Probado por partes: con solo la forma inicial lo dibujado casi no cambia; con solo la racha, aunque fuera sin el suavizado nuevo, sí. Después, con la coherencia solo en la mano que se dibuja pero en toda la mano y también con las rachas de dos o tres cuadros (hay en 55 brazos de R y 89 de P) y las lecturas que van y regresan, el brazo ya no cambiaba, pero la mano de AYUDAR, aprobada, se volteaba más (101° → 144°) y CONSTRUIR también (146° → 171°). Por eso quedó como está abajo: solo rachas de 0.3 s o más, solo junto a ellas y solo en la mano que se dibuja.

#### Qué cambió (en general, con interruptor, sin excepciones por glosa)

1. **La forma se queda como empieza** (`web/limites.js`: `FORMA_INICIAL`, `formaComoEmpieza`, dentro de `estabilizarForma`; interruptor `OPCIONES_MANO.formaInicial`). En cada mano, con los cuadros confiables y vistos:
   - **la forma del inicio** es la primera corrida (cuadros seguidos con la misma configuración, con los umbrales de la ronda 4) que **se lee bien**: al menos 0.2 s de cuadros confiables. Solo cuenta si empieza en los primeros 0.2 s y está lejos de la mano relajada (1.5 umbrales o más: cerca de ella puede ser la mano todavía formándose). Si no, esa mano queda como en la ronda 4;
   - **la salida** (las corridas del final que son la mano relajada) queda como estaba;
   - entre las dos, un tramo que se aparta de la forma del inicio y **regresa** a ella **se quita**: toma la forma del inicio (la mediana de los cuadros que se le parecen), con una rampa de 0.15 s desde los cuadros de los lados. Así se quitan los intentos (abre, cierra, vuelve a abrir: TÍA) y los cambios a media seña que no se quedan (FEO), aunque estén bien vistos;
   - **salvo** que el tramo muestre una forma clara, que dura **0.7 s o más** (por tiempo, con al menos 0.2 s de cuadros confiables), o una que se aparta de la mano relajada 0.25 umbrales más que la del inicio (la mano que termina de formarse, como el puño de MECANICO);
   - un tramo que **no regresa** (la forma nueva dura hasta el final: algo femenino, la mano derecha de TÍA) queda como en la ronda 4.
   - Lo de la ronda 4 (`formaEstable`) sigue igual donde no se encima con esto. La regla del cuerpo resuelve con los dedos de la ronda 3 (`dedosRegla`), como en la ronda 4. No se usa en la mano que corrige la tabla para señalar ni en las letras.
2. **La mano no se voltea por una racha de lecturas malas** (`web/limites.js`: `COHERENCIA`, `rachasDeSaltos`, `coherenciaDeOrientacion`; `web/avatar.js`: `orientarSinRuido`; interruptor `OPCIONES_MANO.orientacionCoherente`, **ahora prendido**).
   - **Racha de saltos**: cuadros seguidos a los que se llega y de los que se sale girando más de 50° por cuadro (750 °/s, sin contar el volteo de palma por dorso), durante **0.3 s o más** (5 cuadros a 15 cuadros/s). Una mano no cambia de dirección de giro a esa rapidez cada cuadro durante 0.3 s: es MediaPipe que la lee mal. Un salto que sigue de largo, o dos o tres cuadros así, pueden ser un giro rápido de la seña, y se dejan.
   - **La regla del cuerpo ya no usa esta confianza**: planea la mano y resuelve el brazo como en la ronda 4. Ya resuelto el brazo, solo en las manos con una racha, la mano se planea otra vez con el codo y la muñeca que se van a dibujar, con la confianza de la orientación y con las manos suavizadas sin mezclar esas lecturas en sus vecinas. Dentro de la racha la mano gira directo de la orientación del cuadro anterior a la del siguiente; en 0.13 s de cada lado pasa poco a poco a la de antes. **En el resto del clip y en todo el brazo queda idéntico a la ronda 4.**
   - **Y solo si no mete nada**: si con la mano nueva algo entra más de 0.5 mm más que con la de antes en algún cuadro de la racha o sus rampas, esa racha queda como en la ronda 4. Pasa en PAPÁ de P: la mano izquierda tiene 14 cuadros de saltos mientras toca la derecha y, con la mano nueva, se metía 2.2 cm en ella (y se tocaban en 4 de 22 cuadros en vez de 17).
   - Hay rachas de 0.3 s o más en 4 brazos de R (la derecha de METRO, DIENTES, HIDALGO y NO-ME-GUSTO) y 5 de P (las mismas tres de UAEMex, la derecha de LENGUA-DE-SEÑAS y la izquierda de PAPÁ, que queda como estaba; el METRO de P es otro clip y no tiene racha).
3. Con `formaInicial` y `orientacionCoherente` en `false`, el avatar dibuja **exactamente como el de la ronda 4**: se compara con la huella de lo que dibujaba el código de `36131f5` en los clips hechos a mano de las rondas 4 y 5 y una frase (`tests/web/fixtures/huella_ronda4.json`, `herramientas/huella_ronda4.mjs`), no consigo mismo. Con todo lo nuevo de las rondas 4 y 5 apagado, sigue igual a la ronda 3 (`huella_ronda3.json`).

#### Los umbrales, con datos

- **`claro` = 0.7 s** (lo que dura una forma a media seña para quedarse aunque después regrese la del inicio). En los tramos que regresan, la forma más larga dura, en R: 0.6 s o menos en todos los que se quitan (FEO 0.6, LIMPIAR 0.47, BOMBERO 0.4; la mayoría, 0.27 s o menos; corrección de la revisión: SUPERMERCADO, 0.4 s, no se quitaba sino que se quedaba por ser la mano que termina de formarse) y 0.8 s o más en los que se quedan (ARREGLAR 0.8, PRIMA 1.33, HERMANA 1.87, HERMANO 2.53). En P: 0.67 s o menos en los que se quitan (AVION 0.67; corrección de la revisión: BICICLETA, 0.4 s, se quedaba por ser la mano que termina de formarse) y 0.8 s o más en los que se quedan (ARREGLAR y REGLA 0.8, DOCTOR 0.93, TIO 1.07, HOSPITAL 1.33, HERMANO 2.53). **Ninguno cae entre 0.67 y 0.8 s**: 0.7 s queda en ese hueco. El más cerca es AVION de P (0.67 s, se quita): revisarlo.
- **`inicio` = 0.2 s** de cuadros confiables para que una forma «se lea bien» (3 cuadros a 15 cuadros/s; como los lados de la forma estable de la ronda 4) y **`arranque` = 0.2 s**: la forma del inicio empieza a más tardar ahí.
- **`margen` = 1.5 umbrales** de la mano relajada y **`formandose` = 0.25 umbrales**: los de la versión que se cortó, que dejan como en la ronda 4 la mano todavía formándose (el puño de MECANICO y de CLASE).
- **`salto` = 50° por cuadro y `racha` = 0.3 s**: con 50° por cuadro hay rachas de dos cuadros o más en 55 brazos de R y 89 de P; de 0.3 s o más, en 4 y 5. Con 60° por cuadro, en METRO solo bajarían 3 de sus 7 cuadros (22, 24 y 27; corrección de la revisión: antes decía 4) y ya no habría racha; con 40°, habría rachas en 14 brazos de R y 17 de P. Arreglar también las rachas cortas cambiaba AYUDAR (arriba).
- **Cuántas manos tienen forma del inicio**: 112 de 548 brazos en R y 75 de 520 en P. En las demás la seña empieza con la mano relajada o formándose, o la forma del inicio no se lee bien, y esa mano queda como en la ronda 4.

#### Números

Estos son los números de la primera versión de la ronda 5; los finales, tras la revisión con dos lentes, están más abajo («Revisión con dos lentes»).

Medido sin navegador con `herramientas/medir_forma.mjs` (la forma de los dedos, los volteos, los brincos, la desviación y el contacto, en lo dibujado y en los datos), `herramientas/comparar_dibujo.mjs` (cuánto cambia lo dibujado: muñeca, codo y los 21 puntos de cada mano) y `herramientas/medir_cruces.mjs` (lo atravesado, en las glosas que cambian: lo demás es idéntico). La ronda 4 es una copia de `web/` de `36131f5`.

| | R | P |
|---|---|---|
| Tramos que regresan a la forma del inicio: se quitan / se quedan por durar claramente / por ser la mano que termina de formarse | 37 / 4 / 6 de 47 | 25 / 6 / 6 de 37 |
| Brazos en que la forma inicial cambia los dedos | 27 (27 glosas) | 21 (21 glosas) |
| Brazos con la forma de los dedos que va y regresa a media seña (más de 60° en 1.2 s o menos) | 171 → 160 (veces 219 → 199) | 207 → 197 (248 → 235) |
| Brazos que cambian de forma del principio al final (en los datos) y se siguen viendo | 97 → 97 de 134 (ninguno se pierde) | 77 → 77 de 115 (ninguno se pierde) |
| Brazos con 0.3 s o más en que la forma no sigue a los datos confiables | 9 → 13 (BOMBERO, BOTA, BUSCAR y COCHE: lo que se quitó a propósito) | 6 → 8 (AVION, BOTA) |
| Brazos con volteo (más de 60° de ida y vuelta en 0.4 s) / de más de 90° | 191 → 189 / 111 → 109 | 258 → 257 / 156 → 154 |
| Brazos en que el volteo baja más de 20° / sube más de 20° | 3 (METRO 121° → 45°, DIENTES 130° → 29°, NO-ME-GUSTO 181° → 114°) / 0 | 3 (DIENTES, NO-ME-GUSTO, LENGUA-DE-SEÑAS 130° → 88°) / 0 |
| Glosas con algo atravesado más de 3 mm | 0 → 0 (lo más, 0.2 mm) | 0 → 0 |
| Cuadros del clip tocándose donde en el clip se tocan | 369 → 367 de 598 (LIMPIAR 9 → 7) | 331 → 328 de 624 (VENTANA 4 → 0, BOTA 0 → 1) |
| … donde en el clip casi se tocan | 103 → 103 de 238 | 47 → 46 de 189 |
| Pegadas donde en el clip están a más de 3 cm / pegadas cerca (0.5–2 cm) | 5 → 5 / 62 → 62 | 10 → 11 / 26 → 26 |
| Glosas con algún brinco | 8 → 8 (ninguno nuevo) | 10 → 10 (ninguno nuevo) |
| Glosas con la muñeca a más de 10 cm del clip | 35 → 35 | 46 → 46 |
| Glosas en que lo dibujado cambia algo | 31 de 280 | 25 de 263 |
| … con la muñeca o el codo más de 2 cm | 2 (BOTA 86 mm; LIMPIAR 39/64 mm) | 3 (BOTA 88 mm, COCINAR 30 mm, PAPÁ 23 mm) |
| Aprobadas (BRAZO, CABEZA, AÑO, GUANTE, AYUDAR, POR-FAVOR, ABRAZAR, ACTOR, CARPINTERO) y deletreo (HOLA, A–G, L–S) | 0 mm | 0 mm |

- **Lo que más cambia es la mano** (los 21 puntos, que incluyen lo que se mueve el brazo): la orientación en las rachas (HIDALGO 208 mm, DIENTES 174, METRO 122, LENGUA-DE-SEÑAS de P 240) y los dedos de la forma inicial (FEO 97 mm, BUSCAR 91, BOMBERO 83, TÍA 72). En HIDALGO cambia la mano en su racha pero su volteo más grande (187°) está en otra parte del clip y no baja.
- **El brazo cambia solo donde cambian los dedos dibujados** (la regla resuelve con los de la ronda 3, pero lo que repara y acerca al final va con los que se dibujan, como en la ronda 4): BOTA 86 mm, LIMPIAR 39/64 mm, COCINAR de P 30 mm, PAPÁ de P 23 mm (la forma inicial quita un tramo de 0.27 s de su mano izquierda). Por la orientación, el brazo no cambia (0 mm).

**Por glosa** (R | P). En cada celda: de dónde sale el clip; veces que la forma de los dedos va y regresa (izq./der.); lo más que la mano va y viene en 0.4 s (izq./der., grados); lo más que la muñeca se aparta del clip (izq./der., mm); cuadros tocándose / donde en el clip se tocan; brincos; y cuánto cambia lo dibujado respecto a la ronda 4 (muñeca/codo/puntos de la mano, mm). Una flecha es ronda 4 → ahora; sin flecha, igual.

| Glosa | R | P |
|---|---|---|
| FEO | [canal-B] dedos 0/1 → 0/0; volteo 0/16; desv 9/0; toca 0/0; brincos 0; cambia 0/0/97 | [uaemex-02] dedos 0/1; volteo 29/113; desv 20/155; toca 0/2; brincos 0; cambia 0/0/0 |
| TIA | [canal-B] dedos 1/0; volteo 148/32; desv 9/0; toca 0/0; brincos 0; cambia 0/0/72 | [uaemex-06] dedos 1/1; volteo 102/70; desv 76/96; toca 0/3; brincos 0; cambia 0/0/0 |
| METRO | [canal-B] dedos 0/1; volteo 30/121 → 30/45; desv 17/200; toca 0/5; brincos 0; cambia 0/0/122 | [uaemex-04] dedos 0/0; volteo 17/134; desv 0/119; toca 0/0; brincos 0; cambia 0/0/0 |
| LIMPIAR | [canal-B] dedos 0/1 → 0/0; volteo 87/62 → 86/67; desv 39/39 → 39/49; toca 9/10 → 7/10; brincos 0; cambia 39/64/96 | [uaemex-09] dedos 0/1; volteo 78/120; desv 44/80; toca 5/8; brincos 0; cambia 0/0/0 |
| BRAZO | [canal-B] dedos 0/2; volteo 54/111; desv 45/90; toca 19/22; brincos 0; cambia 0/0/0 | [uaemex-04] dedos 0/0; volteo 37/53; desv 11/1; toca 1/1; brincos 0; cambia 0/0/0 |
| CABEZA | [canal-B] dedos 0/0; volteo 0/21; desv 9/0; toca 0/0; brincos 0; cambia 0/0/0 | [uaemex-01] dedos 0/0; volteo 22/18; desv 0/0; toca 0/0; brincos 0; cambia 0/0/0 |
| AÑO | [canal-B] dedos 0/1; volteo 103/87; desv 65/65; toca 5/6; brincos 0; cambia 0/0/0 | [uaemex-06] dedos 0/0; volteo 29/16; desv 62/2; toca 0/0; brincos 0; cambia 0/0/0 |
| GUANTE | [uaemex-01] dedos 0/1; volteo 25/135; desv 48/48; toca 11/14; brincos 0; cambia 0/0/0 | [uaemex-01] dedos 0/1; volteo 25/135; desv 48/48; toca 11/14; brincos 0; cambia 0/0/0 |
| AYUDAR | [iteso-0] dedos 2/1; volteo 101/68; desv 20/257; toca 6/20; brincos 0; cambia 0/0/0 | [iteso-0] dedos 2/1; volteo 107/94; desv 34/171; toca 14/20; brincos 0; cambia 0/0/0 |
| POR-FAVOR | [propio-p4] dedos 0/0; volteo 13/9; desv 37/38; toca 13/13; brincos 0; cambia 0/0/0 | [propio-p4] dedos 0/0; volteo 13/9; desv 37/38; toca 13/13; brincos 0; cambia 0/0/0 |
| ABRAZAR | [canal-B] dedos 0/1; volteo 70/34; desv 71/183; toca 0/1; brincos 0; cambia 0/0/0 | [uaemex-03] dedos 0/1; volteo 123/58; desv 0/0; toca 0/0; brincos 0; cambia 0/0/0 |
| ACTOR | [uaemex-03] dedos 0/0; volteo 31/107; desv 28/28; toca 0/16; brincos 0; cambia 0/0/0 | [uaemex-03] dedos 0/0; volteo 31/107; desv 28/28; toca 0/16; brincos 0; cambia 0/0/0 |
| CARPINTERO | [canal-D] dedos 1/0; volteo 27/82; desv 4/4; toca 1/1; brincos 0; cambia 0/0/0 | [uaemex-04] dedos 2/1; volteo 84/78; desv 14/83; toca 2/2; brincos 0; cambia 0/0/0 |
| CONSTRUIR | [iteso-1] dedos 0/1; volteo 146/93; desv 236/274; toca 0/3; brincos 0; cambia 0/0/0 | [iteso-1] dedos 0/1; volteo 146/93; desv 236/274; toca 0/3; brincos 0; cambia 0/0/0 |
| TAMAULIPAS | [uaemex-02] dedos 1/1; volteo 147/234; desv 18/402; toca 2/8; brincos 0; cambia 0/0/0 | [uaemex-02] dedos 1/1; volteo 144/120; desv 290/102; toca 1/8; brincos 1; cambia 0/0/0 |
| HIDALGO | [uaemex-01] dedos 0/1; volteo 12/187; desv 0/0; toca 0/0; brincos 0; cambia 0/0/208 | [uaemex-01] dedos 0/1; volteo 12/187; desv 0/0; toca 0/0; brincos 0; cambia 0/0/208 |
| DIENTES | [uaemex-01] dedos 0/0; volteo 14/130 → 14/29; desv 0/0; toca 0/0; brincos 0; cambia 0/0/174 | [uaemex-01] dedos 0/0; volteo 14/130 → 14/29; desv 0/0; toca 0/0; brincos 0; cambia 0/0/174 |
| NO-ME-GUSTO | [uaemex-01] dedos 0/1; volteo 15/181 → 15/114; desv 2/2; toca 0/0; brincos 0; cambia 0/0/90 | [uaemex-01] dedos 0/1; volteo 15/181 → 15/114; desv 2/2; toca 0/0; brincos 0; cambia 0/0/90 |
| LENGUA-DE-SEÑAS | [canal-B] dedos 0/1 → 0/0; volteo 0/37; desv 9/0; toca 0/0; brincos 0; cambia 0/0/115 | [uaemex-01] dedos 0/0; volteo 91/130 → 91/88; desv 5/6; toca 1/1; brincos 0; cambia 0/0/240 |
| BOTA | [uaemex-04] dedos 0/2 → 0/0; volteo 85/195 → 85/181; desv 231/292 → 230/274; toca 0/5; brincos 0; cambia 86/60/133 | [uaemex-04] dedos 0/2 → 0/0; volteo 85/174 → 85/180; desv 230/301 → 229/254; toca 0/5 → 1/5; brincos 0; cambia 88/46/111 |
| DEPORTE | [iteso-0] dedos 4/2 → 4/1; volteo 162/108; desv 199/412; toca 7/17; brincos 1; cambia 1/1/100 | [iteso-0] dedos 4/2 → 4/1; volteo 163/102; desv 200/448; toca 8/17; brincos 1; cambia 1/1/100 |
| BUSCAR | [canal-B] dedos 0/3 → 0/0; volteo 0/93; desv 9/0; toca 0/0; brincos 0; cambia 0/0/91 | [uaemex-01] dedos 0/1; volteo 19/123; desv 0/8; toca 0/0; brincos 0; cambia 0/0/0 |
| BOMBERO | [canal-B] dedos 0/2 → 0/0; volteo 0/78; desv 9/6; toca 0/0; brincos 0; cambia 0/0/83 | [uaemex-03] dedos 1/1; volteo 130/172; desv 0/157; toca 0/1; brincos 0; cambia 0/0/0 |
| PAPA | [canal-C] dedos 0/1; volteo 0/8; desv 9/0; toca 0/0; brincos 0; cambia 0/0/0 | [propio-p3t4] dedos 1/0; volteo 95/70; desv 124/44; toca 17/22; brincos 0; cambia 23/23/37 |
| COCINAR | [canal-B] dedos 0/0; volteo 39/60; desv 80/19; toca 1/3; brincos 0; cambia 0/0/0 | [iteso-0] dedos 1/2 → 0/2; volteo 51/91; desv 71/80; toca 12/18; brincos 0; cambia 30/22/101 |
| VENTANA | [canal-B] dedos 0/0; volteo 51/156; desv 156/20; toca 5/9; brincos 0; cambia 0/0/25 | [uaemex-01] dedos 1/1 → 0/1; volteo 110/100 → 110/98; desv 16/16; toca 4/5 → 0/5; brincos 0; cambia 7/6/74 |
| SUPERMERCADO | [canal-B] dedos 1/3; volteo 60/119; desv 29/91; toca 1/2; brincos 0; cambia 0/0/0 | [uaemex-01] dedos 1/1 → 1/0; volteo 35/88; desv 0/22; toca 0/0; brincos 0; cambia 0/0/123 |
| AVION | [canal-B] dedos 0/1; volteo 0/54; desv 9/63; toca 0/0; brincos 0; cambia 0/0/0 | [iteso-0] dedos 0/1 → 0/0; volteo 12/64; desv 0/0; toca 0/0; brincos 0; cambia 0/0/60 |

En resumen, de las tres quejas:
- **FEO** (R): la mano derecha ya no cambia el pulgar ni dobla el índice a media seña; se queda con la forma del inicio (que es también la del final). El brazo no cambia.
- **TÍA** (R): el índice izquierdo ya no se estira a medias de 0.2 a 0.47 s ni de 0.93 a 1.13 s (se queda doblado, 147–161°); la mano derecha sigue pasando a índice estirado a los 1.53 s y así termina (lo femenino). De 1.2 a 1.33 s, cuando la mano izquierda se va, los otros dedos se abren un poco (como en los datos y en la ronda 4).
- **METRO** (R): la mano derecha ya no se voltea en la racha: ahí gira parejo, 6° por cuadro (lo más que va y viene en 0.4 s, 121° → 45°; el paso más grande de un cuadro al siguiente, 42° → 16°). Los 45° que quedan están justo antes de la racha (1.03 a 1.43 s), donde la regla del cuerpo empieza a apartar la muñeca derecha. El brazo queda idéntico a la ronda 4. METRO de P es otro clip (UAEMex) y no cambia (134°).
- **LIMPIAR** (R, «ya mejoró»): el índice ya no se dobla a 0.33–0.47 s (un intento de tres cuadros, 91–170°) y de 1.27 a 1.93 s se queda en la L (la ronda 4 lo llevaba poco a poco de 22° a 88°); desde 2.4 s se sigue doblando, como en la ronda 4 (la mano que se va). Pero con esos dedos cambia lo que la regla acerca al final: el brazo se mueve 39/64 mm (muñeca/codo) y las manos se tocan en 7 de 10 cuadros (antes 9). **Revisar a ojo.**
- **Aprobadas** y deletreo: 0 mm en las dos animaciones.

#### Pruebas

`tests/web/forma_inicial.test.mjs` (16 pruebas nuevas, 3 con datos de verdad; los clips hechos a mano en `tests/web/clips_ronda5.mjs`, todos con sus cuadros bien vistos, que es lo que la forma estable de la ronda 4 no tocaba). Las de lo nuevo revisan también que con la ronda 4 (las dos opciones apagadas) fallan:
- **un intento** que abre, cierra y vuelve a abrir el índice (como TÍA) se quita: el índice queda a 30° o menos del puño (con la ronda 4 se estiraba más de 100°), y fuera de los dos intentos todo queda idéntico a la ronda 4;
- **un cambio a media seña que no se queda** (0.6 s abierta, bien vista, entre dos tramos de L, como FEO) se quita (con la ronda 4 el dedo medio se estiraba más de 150°);
- **un cambio real que se queda hasta el final** (el puño 1 s y luego el índice estirado hasta el final, como lo femenino) queda idéntico a la ronda 4;
- quedan idénticos a la ronda 4: una forma que dura claramente (0.8 s), la mano que termina de formarse (casi relajada → puño, y garra → puño → garra, como MECANICO), un clip que empieza con la mano relajada, una forma del inicio cerca de la relajada (`margen`) y una mano que no se ve los primeros 0.33 s (`arranque`); con `claro` de 0.5 s el cambio de 0.6 s se queda (el umbral decide);
- la regla del cuerpo resuelve con los dedos de la ronda 3, la mano que no cambió no tiene `dedosRegla`, y la mano de la tabla para señalar no se toca;
- en el avatar entero (con su suavizado), la mano dibujada del intento ya no estira el índice (va y viene 40° o menos; con la ronda 4, más de 120°);
- **la mano que se voltea por ruido**: una racha de lecturas malas de la palma (como METRO) gira 30° o menos de ida y vuelta en 0.4 s (con la ronda 4, 60° más); con la racha **el brazo queda idéntico a la ronda 4** (0 mm) y lejos de ella la mano también; **una racha corta** (dos cuadros) no se toca; un giro rápido de la seña (un salto de 75° y sigue) no baja la confianza;
- las letras del deletreo se dibujan idénticas a la ronda 4;
- **la huella de la ronda 4**: con lo nuevo apagado, lo dibujado es idéntico al del código de `36131f5` en los clips de las rondas 4 y 5 y una frase; con lo nuevo, el intento, el cambio que no se queda y la racha cambian, y lo femenino no;
- con los datos de verdad (`LSM_ANIMACIONES`): FEO y TÍA del canal ya no cambian los dedos a media seña y la mano derecha de TÍA sigue cambiando hasta el final; las femeninas (HERMANA, PRIMA, SOBRINA, NOVIA, ABUELA, ESPOSA) que cambiaban de forma del principio al final siguen cambiando; la mano derecha de METRO del canal ya no se voltea (60° o menos); y las aprobadas cambian 1 mm o menos respecto a la ronda 4, con el deletreo idéntico.

En `tests/web/forma_contacto.test.mjs`, las pruebas de la forma estable de la ronda 4 corren ahora con `formaInicial` apagada (prueban lo de la ronda 4 solo) y «la ronda 3» es con las dos formas apagadas. `herramientas/avatar_sin_navegador.mjs` copia también `orientarSinRuido`.

Para ver que atrapan errores, puse 17 a propósito, uno por uno, en copias de `web/` (`AVATAR_RAIZ`), sin datos de verdad. **Con 13 falla al menos una prueba**: `claro` en 0 o muy grande; no quitar los tramos que regresan; ignorar `formandose`, `margen` o `arranque`; usar la forma inicial en la mano de la tabla; sin rachas; aceptar rachas de dos cuadros; no orientar la mano al final; meter la coherencia antes de la regla (el brazo cambia); sin el giro en el mundo dentro de la racha; sin las manos suavizadas sin la lectura mala. **No las atrapa ninguna**: `salto` de 40° o de 60° por cuadro (los clips hechos a mano saltan 70–110°: los umbrales se justifican con los datos, arriba) y quitar la rampa de la forma inicial; quitar el «solo junto a la racha» parecía equivalente (con peso 0 la mezcla ya da la mano de antes), pero la revisión encontró que en los datos no lo es (lejos de la racha la mano cambiaba hasta 12 cm en NO-ME-GUSTO y PAPÁ de P): ahora tiene prueba (abajo, «Revisión con dos lentes»).

Corridas:
- `node --test tests/web/*.test.mjs`: 241 pruebas; pasan 223, fallan 0, se omiten 16 (las de datos de verdad) y 2 pendientes (`todo`, como en las rondas 3 y 4).
- `pytest`: pasan 317. `herramientas/revisar.py`: todo en orden.
- Con los datos de verdad (`LSM_ANIMACIONES`; `forma_inicial`, `forma_contacto`, `cruces` y `senalar`): 95 pruebas en cada animación.
  - **vista previa**: pasan 88; fallan 3, y las tres fallan igual con el código de la ronda 4 en esta vista previa: «lo aprobado casi no cambia respecto a la ronda 3» (AYUDAR, la mano 6.2 mm con tope de 6; esta vista previa es otra que la de la ronda 4, y AYUDAR queda idéntica a la ronda 4), «las aprobadas y AYUDAR como en la ronda 2» (su referencia es la publicada) y la de la tabla para señalar (el codo de TU a 3.28 m/s, de las Partes 2 y 3); 1 se omite y 3 pendientes.
  - **publicada**: pasan 91, fallan 0, una se omite y 3 pendientes.

#### Lo que no salió y queda por revisar

- **Revisar a ojo FEO, TÍA y METRO** (la vista previa) con lo de esta ronda. En TÍA, de 1.2 a 1.33 s, cuando la mano izquierda se va, el índice pasa de 200° a 133° y los otros dedos se abren un poco: está dentro de la misma configuración (por los umbrales) y queda como en la ronda 4; si se ve como otro intento, habría que tratar la salida de la mano.
- **LIMPIAR**: la L se queda más tiempo, pero el brazo se mueve 4–6 cm y las manos se tocan en 7 de 10 cuadros (antes 9). Si se veía mejor en la ronda 4, se puede apagar `formaInicial` solo para comparar.
- **Las que más cambia la forma inicial** y nadie ha revisado: BOTA (el brazo 8.6 cm), BUSCAR, BOMBERO, COCHE (la forma ya no sigue a los datos 0.3–0.5 s: ¿eran intentos o parte de la seña?), CAMIONETA, DEPORTE, EXAMEN, SÁBADO, VENTANA (en P se tocan en 0 de 5 cuadros, antes 4), COCINAR de P (3 cm), PAPÁ de P (2.3 cm) y AVION de P (0.67 s, lo más cerca del umbral de 0.7 s).
- **Las de rachas**: DIENTES, NO-ME-GUSTO, HIDALGO y LENGUA-DE-SEÑAS cambian la mano en su racha. En HIDALGO el volteo más grande está en otra parte del clip y no baja. NO-ME-GUSTO baja de 181° a 114°, pero le queda un volteo.
- **Solo 112 de 548 brazos (R) y 75 de 520 (P) tienen una forma del inicio que se lea bien**: en los demás la seña empieza con la mano relajada o formándose. Ahí la forma queda como en la ronda 4 (solo la forma estable de las lecturas dudosas). La idea de la integrante («en todas las señas») no llega a esas.
- **Un tramo que no regresa queda como estaba.** Si la forma cambia a media seña y luego cambia otra vez a una tercera que dura hasta el final, lo de en medio no se quita. Probado y quitado: dejar la forma del inicio hasta el final cuando no se ve otra forma cambiaba los dedos de CABEZA, aprobada.
- **El volteo de METRO no llega a cero** (45°, de 1.03 a 1.43 s, antes de la racha): es lo que la regla del cuerpo mueve el antebrazo cuando empieza a apartar la muñeca derecha (hasta 16 cm) para que no se meta en la izquierda. Arreglarlo es cambiar la regla, que ahora queda igual que en la ronda 4.
- **Pruebas que no atrapan**: los umbrales de la racha (40° o 60° por cuadro) y la rampa de la forma inicial; se justifican con los datos.
- Lo de rondas anteriores sigue igual: CARPINTERO espera el clip nuevo, CONSTRUIR (ITESO) mete un brazo en la panza, ESPOSO no se agarra.

#### Revisión con dos lentes (2026-12-09)

Dos revisores independientes, cada uno con sus propios guiones y sin cambiar nada del repo:
- **lente «movimiento»**: midió lo dibujado cuadro por cuadro en R, F y P;
- **lente «reglas»**: leyó el código, probó casos límite con clips hechos a mano y puso errores a propósito en copias de `web/`.

Además de R y P se midió **F**, la vista previa nueva (`animaciones_vista_final.json`, 280 glosas), que la primera versión no había medido. En F, FEO, TÍA y METRO son el mismo clip que en R, byte por byte, y LIMPIAR es otro clip (canal-C).

**Lo que salió bien:**
- FEO y TÍA ya no cambian los dedos a media seña en R ni en F; la mano derecha de TÍA sigue cambiando hasta el final.
- El volteo de METRO baja en R (121° → 45°) y en F (89° → 54°), con el brazo idéntico a la ronda 4.
- Las aprobadas y el deletreo quedan en 0 mm en las tres animaciones (salvo LIMPIAR en R, ya descrita arriba), también en frases.
- Ninguna seña pierde su cambio de forma hasta el final; en F son 93 de 132 brazos, como en la ronda 4.
- Nada se atraviesa más de 3 mm, ningún brinco es nuevo y `senalar.js` no cambia.
- El código no tiene índices fuera de rango, divisiones por cero ni NaN.
- «Repetir» a media seña da 0 mm de diferencia, y a 30, 60 y 120 cuadros/s de dibujo la racha y el intento se arreglan igual.
- Casi todos los números de arriba coinciden con lo que midieron; las cuatro frases que no coincidían ya quedaron corregidas arriba.

**Las dos pruebas de AYUDAR que fallan con R no son de esta ronda.** Las pruebas de la ronda 4, con el código de la ronda 4, fallan igual: «la muñeca se aparta 257.2 mm (ronda 2: 171.0)» y «la mano 6.2 mm (tope 6.0)». En F solo falla la primera (186.0 mm), y en P pasan las dos. El clip de AYUDAR es idéntico en las tres animaciones. Lo que cambia es la referencia: sale de P, y el esqueleto y el reposo dependen del archivo entero.

**Lo que se encontró y se corrigió.** Todo es general, va dentro de los interruptores que ya existen (`formaInicial` y `orientacionCoherente`) y no tiene excepciones por glosa:

1. **Una mano que no se ve no «regresa»** (`FORMA_INICIAL.oculta` = 0.2 s; `formaComoEmpieza` recibe ahora `visto`). Antes, los cuadros sin ver contaban como parte del tramo que regresa. Así se borraban formas reales seguidas de una oclusión: en VENTANA de P, el índice izquierdo estirado y luego 9 cuadros sin verse se quitaban, y las manos pasaban de tocarse en 17 de 18 cuadros (60 cuadros/s) a 0. Ahora, un tramo en que la mano no se vio 0.2 s o más (lo que tarda una forma en «leerse bien») queda como en la ronda 4. Eso cambia, respecto a la primera versión: BOTA (el brazo se movía 8.6–9.5 cm en R, F y P), DEPORTE y EXAMEN (un tramo cada una), y en P también SUPERMERCADO, BICICLETA y VENTANA.
2. **La forma del inicio no se impone a una más larga** (dentro de `formaComoEmpieza`). Si el tramo dura más que todo lo que la mano está en la forma del inicio, queda como estaba. Con un puño mal leído 0.2 s al empezar, 0.8 s de L se dibujaban como puño. En los datos esto cambia BOMBERO (R y F: un tramo de 1.07 s con una forma del inicio de 0.2 s) y AVION de P (0.73 s; era el caso más cerca del umbral de 0.7 s).
3. **La rampa de la mano que se orienta otra vez crece si la mano queda muy girada** (`COHERENCIA.giroRampa` = 375 °/s, la mitad de `salto`, y `rampaMaxima` = 0.5 s; en `orientarSinRuido`). Al salir de la racha, la mano nueva de NO-ME-GUSTO iba 94° apartada de la de antes, y en 2 cuadros giraba 64° en uno (15–17° por cuadro a 60 cuadros/s; en la ronda 4, 11°). Ahora la rampa de cada lado dura lo necesario para no pasar de 375 °/s. Lo más rápido que gira es 10° por cuadro, y su volteo baja más: 181° → 99° (antes 114°).

**Probado y quitado:** no contar una última vuelta corta (menos de 0.4 s) a la forma del inicio antes de que la mano se vaya. Servía para que un cambio real corto al final se respetara (caso hecho a mano), pero **deshacía el arreglo de TÍA**: el segundo intento del índice izquierdo (0.87–1.13 s) volvía. También cambiaba BUSCAR, CAMIONETA, COLLAR y LENGUA-DE-SEÑAS. Queda pendiente (abajo).

**Números finales** (ronda 4 → primera versión → revisada; con una sola cifra, igual en las tres). Medido con `herramientas/medir_forma.mjs`, `comparar_dibujo.mjs` y `medir_cruces.mjs` (todas las glosas, también las que no cambian), a 60 cuadros/s.

| | R | F | P |
|---|---|---|---|
| Brazos con la forma que va y regresa a media seña (veces) | 171 (219) → 160 (199) → 163 (204) | 178 (222) → 164 (197) → 167 (202) | 207 (248) → 197 (235) → 202 (241) |
| Brazos que cambian de forma hasta el final y se siguen viendo | 97 de 134 | 93 de 132 | 77 de 115 |
| Brazos con 0.3 s o más en que la forma no sigue a los datos | 9 → 13 → 11 | 10 → 14 → 12 | 6 → 8 → 6 |
| Brazos con volteo / de más de 90° | 191 / 111 → 189 / 109 | 179 / 99 → 177 / 98 | 258 / 156 → 257 / 154 |
| Volteos que bajan más de 20° (ninguno sube) | METRO 121 → 45, DIENTES 130 → 29, NO-ME-GUSTO 181 → 114 → 99 | METRO 89 → 54, DIENTES 130 → 29, NO-ME-GUSTO 181 → 114 → 99 | DIENTES 130 → 29, LENGUA-DE-SEÑAS 130 → 88, NO-ME-GUSTO 181 → 114 → 99 |
| Glosas con algo atravesado más de 3 mm (lo más) | 0 (2.1 mm) | 0 (1.3 mm) | 0 (1.4 mm) |
| Cuadros tocándose donde en el clip se tocan (15 cuadros/s) | 369 → 367 → 367 de 598 | 391 de 610 | 331 → 328 → 331 de 624 |
| Contacto conservado (`medir_cruces`, 60 cuadros/s) | 1376 → 1369 → 1369 de 2432 | 1457 → 1454 → 1455 de 2486 | 1212 → 1194 → 1210 de 2471 |
| Pegadas a más de 3 cm / pegadas cerca | 5 / 62 | 10 / 61 | 10 / 26 → 11 / 26 |
| Glosas con algún brinco | 8 (ninguno nuevo) | 5 (ninguno nuevo) | 10 (ninguno nuevo) |
| Glosas con la muñeca a más de 10 cm del clip | 35 | 31 | 46 |
| Glosas en que lo dibujado cambia | 31 → 29 | 35 → 33 | 25 → 20 |
| … con la muñeca o el codo más de 2 cm | BOTA 86, LIMPIAR 39/64 mm → solo LIMPIAR | BOTA 95 mm → ninguna | BOTA 88, COCINAR 30, PAPÁ 23 mm → COCINAR, PAPÁ |
| Aprobadas y deletreo | 0 mm | 0 mm | 0 mm |

**Por glosa** (R | F | P). En cada celda: el origen del clip; las veces que la forma va y regresa (izq./der.); el volteo (izq./der., grados); los cuadros tocándose / donde en el clip se tocan; y cuánto cambia lo dibujado respecto a la ronda 4 (muñeca/codo/mano, mm). Una flecha es ronda 4 → revisada; con dos flechas, ronda 4 → primera versión → revisada.

| Glosa | R | F | P |
|---|---|---|---|
| FEO | [canal-B] dedos 0/1 → 0/0; volteo 0/16; cambia 0/0/97 | igual que R | [uaemex-02] dedos 0/1; volteo 29/113; cambia 0 (otro clip: la mano se está formando al empezar) |
| TÍA | [canal-B] dedos 1/0; volteo 148/32; cambia 0/0/72 (la derecha, 0) | igual que R | [uaemex-06] cambia 0 |
| METRO | [canal-B] volteo 30/121 → 30/45; toca 0/5; cambia 0/0/122 | [canal-B] volteo 33/89 → 33/54; cambia 0/0/117 | [uaemex-04] volteo 17/134; cambia 0 (sin racha) |
| LIMPIAR | [canal-B] dedos 0/1 → 0/0; toca 9/10 → 7/10; cambia 39/64/96 | [canal-C] cambia 0 | [uaemex-09] cambia 0 |
| BRAZO, CABEZA, AÑO, GUANTE, AYUDAR, POR-FAVOR, ABRAZAR, ACTOR, CARPINTERO, deletreo | 0 mm | 0 mm | 0 mm |
| VENTANA | [canal-B] cambia 0/0/25 | igual que R | [uaemex-01] dedos 1/1 → 0/1 → 1/1; toca 17/18 → 0/18 → 17/18 (60 cuadros/s); cambia 7/6/74 → 0 |
| BOTA | [uaemex-04] dedos 0/2 → 0/0 → 0/2; volteo 85/195 → 85/181 → 85/195; cambia 86/60/133 → 0 | cambia 95/65/95 → 0 | cambia 88/46/111 → 0 |
| BOMBERO | [canal-B] dedos 0/2 → 0/0 → 0/2; cambia 0/0/83 → 0 | igual que R | [uaemex-03] cambia 0 |
| NO-ME-GUSTO | [uaemex-01] volteo 15/181 → 15/114 → 15/99; paso más rápido 11° → 17° → 10° por cuadro; cambia 0/0/90 → 0/0/108 | igual que R | igual que R |
| DIENTES | [uaemex-01] volteo 14/130 → 14/29; cambia 0/0/174 | igual | igual |
| HIDALGO | [uaemex-01] volteo 12/187 (no baja); cambia 0/0/208 | igual | igual |
| LENGUA-DE-SEÑAS | [canal-B] dedos 0/1 → 0/0; cambia 0/0/115 | igual que R | [uaemex-01] volteo 91/130 → 91/88; cambia 0/0/240 |
| BUSCAR | [canal-B] dedos 0/3 → 0/0; cambia 0/0/91 | igual que R | [uaemex-01] cambia 0 |
| DEPORTE | [iteso-0] dedos 4/2 → 4/1; cambia 1/1/100 → 1/1/37 | [canal-F] dedos 0/2 → 0/1; cambia 0.6/0.4/95 | [iteso-0] como R |
| EXAMEN | [uaemex-01] dedos 0/2 → 0/0 → 0/1; cambia 0/0/64 | igual que R | igual que R |
| BARCO | toca (60 cuadros/s) 24 → 21 de 63; cambia 9/7/70 | igual que R | cambia 0 |
| SUPERMERCADO | [canal-B] cambia 0 | | [uaemex-01] dedos 1/1 → 1/0 → 1/1; cambia 0/0/123 → 0 |
| AVION, BICICLETA | | | [iteso-0] cambian 0/0/60 y 0/0/35 → 0 |
| COCINAR, PAPÁ | | | [iteso-0] 30/22/101; [propio-p3t4] 23/23/37 (sin cambio con la revisión) |

**Pruebas nuevas** (`tests/web/forma_inicial.test.mjs`, «revisión: …»): 6 sin datos y 1 con datos de verdad.
- **Mano que no se ve:** 0.2 s sin verse a media seña queda como en la ronda 4; con 0.13 s, se quita; con `oculta` de 0.27 s, también se quita (el umbral decide).
- **Lectura mala al empezar:** una lectura mala de 0.2 s no impone su forma a 0.8 s de la seña.
- **A 30 cuadros/s, la forma:** decide igual que a 15 (el intento, el cambio que no se queda y una forma breve al empezar), y la forma clara queda como en la ronda 4.
- **A 30 cuadros/s, la racha:** interpolada, se detecta y no voltea la mano (en la ronda 4, 60° más); la racha corta sigue siendo corta.
- **Solo junto a la racha:** un pico lejos de la racha queda como con la opción apagada.
- **Solo si no mete nada:** una racha mientras el puño se apoya en la palma no mete una mano en la otra.
- **Con datos de verdad:** al salir de una racha, la mano no gira más rápido que en la ronda 4.

**Errores puestos a propósito** (copias de `web/` con `AVATAR_RAIZ`). La revisión comprobó los 17 de arriba con el código de la primera versión: 13 se atrapan, y `salto` de 60° también se atrapa con datos R. De los 9 nuevos, **todos se atrapan**:
- `oculta` ignorada, `larga` ignorada, `claro` medido en cuadros de 15, `minimo` fijo en 3 cuadros, `racha` fija en 5 cuadros, `salto` por cuadro, sin «solo junto a la racha» y sin «solo si no mete nada»: los atrapa alguna prueba sin datos;
- la rampa fija: solo la prueba con datos (NO-ME-GUSTO, 17° por cuadro contra 11° de la ronda 4).

Siguen sin atraparse: `salto` de 40°, quitar la rampa de la forma, `inicio` de 0.07 s, «sin la forma fija» y «cualquier vuelta cuenta». Solo cambian datos de verdad. `parecida`, `lejania` y el umbral «dentro» los atrapa la prueba de FEO y TÍA, pero solo con R.

**Corridas:**
- `node --test tests/web/*.test.mjs`: 248 pruebas; pasan 228, fallan 0, se omiten 18 (las de datos de verdad) y 2 pendientes (`todo`, como antes).
- Con los datos de verdad (`LSM_ANIMACIONES`; `cruces`, `forma_contacto` y `forma_inicial`; 70 pruebas en cada animación):
  - R: pasan 64, fallan 2 (las dos de AYUDAR, iguales con la ronda 4);
  - F: pasan 65, falla 1 (AYUDAR 186.0 mm, igual con la ronda 4);
  - P: pasan 66, fallan 0.
  - En las tres, 1 se omite y 3 pendientes.
- `herramientas/revisar.py`: todo en orden.

**Lo que queda por revisar:**
- **A ojo, en F** (la vista que va a ver la integrante): FEO, TÍA y METRO. METRO de F queda en 54°, cerca del umbral de volteo de 60°: el máximo está antes de la racha (1.05 s), donde la regla del cuerpo empieza a apartar la muñeca.
- **TÍA:** de 1.13 a 1.27 s el índice izquierdo se estira un poco (134°, 27° desde la forma del inicio), y al irse la mano los otros dedos se abren, como en la ronda 4.
- **Un cambio real corto al final** (0.5 s), seguido de 0.2 s en la forma del inicio antes de que la mano se vaya, se quita. Hoy solo pasa en un caso hecho a mano; el arreglo probado rompía TÍA.
- **Lo que la forma inicial todavía cambia y nadie ha visto:**
  - EXAMEN (R, F y P: un tramo con 2 cuadros sin verse);
  - BICICLETA de R y F (la mano, 87 mm);
  - BARCO de R y F (se tocan en 21 de 63 cuadros, antes 24; la Parte 7 no lo decía);
  - LIMPIAR de R (el brazo, 4–6 cm);
  - COCINAR y PAPÁ de P (2–3 cm).
- **Lo femenino en F** (tramos de 0.2–0.4 s que se quitan; revisar a ojo): HERMANA derecha (1.40–1.60 s), HERMANO derecha, PRIMO izquierda, ABUELO derecha, NIÑO derecha y JOVEN izquierda.
- **Las rachas:** en DIENTES la mano gira 162° seguidos en 0.7 s (no se sabe si esa orientación final es buena o también es lectura mala), HIDALGO no baja y LENGUA-DE-SEÑAS de P baja a 88°.
- **Los clips de P que no cambian:** FEO (la mano derecha cierra los dedos a media seña) y METRO (134°) son otros clips; ahí la forma del inicio no se lee bien o no hay racha, y quedan como en la ronda 4.
- **Umbrales de la racha:**
  - van en °/s, pero el ruido de MediaPipe es por cuadro: si cada lectura se repite en dos cuadros, nunca hay racha (todos los datos están a 15 cuadros/s);
  - `rachasDeSaltos` mira el tamaño del salto, no que cambie de dirección;
  - quedaron justos para METRO (sus cuadros 27 y 28 saltan 51°).

### Parte 8 · Preparar en segundo plano (el teléfono, 2026-12-09)

La primera vez que sale una glosa hay que prepararla: planear su clip (la mano, los dedos, la tabla para señalar, la regla del cuerpo) y sus transiciones. Eso se hacía en el hilo que dibuja, y en un teléfono lento la animación se trababa. La integrante eligió **preparar las señas en segundo plano**, sin cambiar cómo se generan ni se publican los archivos. Todo se midió con la vista previa F (`animaciones_final.json`, 280 glosas); «antes» es la ronda 5 (`1afb288`).

**Qué tardaba** (en node, `herramientas/medir_preparacion.mjs`):

- planear un clip: mediana 0.10 s, p90 0.30 s, la peor 1.27 s (TAXI); el 89 % es la regla del cuerpo (`resolverClip`);
- una transición entre glosas ya planeadas: 15–20 ms; el regreso escalonado al reposo, 0.22 s (antes se volvía a calcular con cada «Repetir»);
- al cargar, armar los 280 clips sin planear: unos 0.15 s.

Todo corría en `requestAnimationFrame` o en `requestIdleCallback`. Un rato libre no parte una tarea, así que la página se trababa igual.

**Lo que se hizo:**

- `web/preparar.js`: lo que no dibuja, movido de avatar.js sin cambiarlo y sin three.js.
- `web/preparar_worker.js`: un Web Worker que lee las animaciones él mismo. Arma la misma línea de tiempo que la página (mismos tokens, misma pose de partida) y le manda, segmento por segmento, la transición, el clip (una vez por glosa) y el codo de las letras.
- `web/segundo_plano.js`: la página pone lo que llega y al dibujar solo interpola. Si algo no ha llegado, el avatar se queda quieto y la página dice «Preparando las señas…». Las transiciones entre poses de siempre se guardan por nombre, así que «Repetir» no espera. Sin Worker, o si el worker falla, todo se calcula en la página como antes.
- Las glosas se piden en cuanto se conoce el texto: al escribir, con lo que oye el micrófono y con la frase que espera turno. En ratos libres el worker planea las demás en orden; se pausa mientras se escribe, se escucha o la página no se ve.
- Al cargar, la página arma sus clips en trozos de 8 ms (`crearPreparacionPorPartes`) mientras el worker empieza.

**Lo dibujado no cambia.** El worker corre el mismo código y la copia de los mensajes conserva cada número: es idéntico bit a bit. Con F se comprobó en los 280 clips (con la tabla), en 281 transiciones, en todo el alfabeto y en lo dibujado a 60 cuadros/s. Armar los clips en trozos también da exactamente lo mismo.

#### Medido: antes → ahora

Chrome sin ventana, con `herramientas/medir_telefono.mjs`; la CPU se frena con el protocolo de depuración. Chrome no deja frenar un worker, así que en una copia de `web/` se frena con `herramientas/frenar_worker.mjs`: cada trabajo tarda 4 o 6 veces más y lo que manda sale al final. Cada cifra es la peor de dos vueltas.

Frase «deporte construir ayudar brazo», con glosas que aún no estaban preparadas. «De golpe»: se manda sin escribirla, el peor caso. «Escrita»: se escribe letra por letra (150 ms cada una) y luego «Señar».

| CPU | | Al cargar: tarea más larga | De golpe: tarea más larga | cuadros perdidos | primera seña | Escrita: primera seña | «Repetir»: tarea más larga | cuadros perdidos |
|---|---|---|---|---|---|---|---|---|
| 1× | antes | 209 ms | 1.0 s | 149 | 1.0 s | — | 182 ms | 9 |
| 1× | ahora | 31 ms | 10 ms | 0 | 1.05–1.21 s | — | 3 ms | 0 |
| 4× | antes | 709 ms | 3.9 s | 609 | 3.9 s | 3.8 s | 705 ms | 43 |
| 4× | ahora | 116 ms | 25 ms | 1 | 7.8–8.0 s | 3.1–3.6 s | 14 ms | 0 |
| 4× | sin worker | 119 ms | 4.1 s | 643 | 4.1 s | — | 765 ms | 49 |
| 6× | antes | 1.0 s | 5.8 s | 917 | 5.8 s | 5.7 s | 1.1 s | 71 |
| 6× | ahora | 174 ms | 36 ms | 2 | 7.3–7.8 s | 2.9–3.4 s | 15 ms | 0 |
| 6× | sin worker | 170 ms | 6.1 s | 961 | 6.1 s | — | 1.1 s | 72 |

- **Ya no se congela.** Con una frase nueva, la tarea más larga del hilo principal baja de 1.0 / 3.9 / 5.8 s a 10 / 25 / 36 ms (1× / 4× / 6×), y los cuadros perdidos, de 149 / 609 / 917 a 0–2. Con «Repetir», de 0.2 / 0.7 / 1.1 s a 3 / 14 / 15 ms.
- **Al cargar:** de 0.2 / 0.7 / 1.0 s a 31 / 116 / 174 ms. Con 4× y 6× quedan de 4 a 8 tareas de 50 a 175 ms: leer el JSON, armar el esqueleto y el primer dibujo.
- **Con la frase de golpe, la primera seña tarda más que antes:** 7.8–8.0 s con 4× (antes 3.9) y 7.3–7.8 s con 6× (antes 5.8). Sin ratos libres tarda 5.3 y 7.1 s. Una parte se va en esperar a que el worker termine la glosa que estaba planeando por su cuenta. La otra es que el worker frenado a mano tarda en lo mismo más que el hilo principal frenado por Chrome; esa parte es aproximada.
- **Escribiendo la frase, la primera seña llega antes:** 3.1–3.6 s con 4× (antes 3.8) y 2.9–3.4 s con 6× (antes 5.7), porque cada palabra se pide en cuanto se teclea el espacio.
- **Pausas a media frase:** con 6×, el avatar se detiene 2 veces (de 2.6 a 3.0 s en total) mientras el worker planea la glosa siguiente. Con 1× y 4×, ninguna.
- **Sin worker** (el respaldo), decir una frase queda como antes; la carga ya no se traba.

#### Revisión (2026-12-09)

Un revisor midió todo otra vez. Lo que salió y cómo quedó:

- **La medición frenaba mal el worker.** Mandaba cada resultado antes de la espera, así que llegaba a la página sin frenar y la primera seña parecía llegar antes que en la ronda 5 (1.9 s con 4× y 2.9 s con 6×; antes, 3.9 y 5.8 s). Ahora `frenar_worker.mjs` guarda lo que manda el worker durante la espera y lo manda al terminar. También frena leer el JSON y armar la línea. La tabla de arriba ya tiene las cifras corregidas.
- **Lo que se escribe no se pedía hasta el final.** Se esperaba a que pasaran 250 ms sin teclear, y escribiendo seguido eso no pasa. Ahora cada palabra se pide al teclear el espacio.
- **Al cargar seguía la tarea de 1 s (con 6×):** era armar de corrido los 280 clips sin planear. Ahora se arman en trozos de 8 ms (`crearPreparacionPorPartes`), y entre trozos se cede el turno con un MessageChannel: con `scheduler.yield`, Chrome solo dibujaba cada 100 ms. Por eso `crearAvatar` ahora es async. Además, darle «Señar» mientras carga ya no recarga la página.
- **Una prueba fallaba a veces (7 ≠ 10).** El worker falso de la prueba anterior seguía planeando aunque se cerrara. Ahora `terminate()` lo detiene, y la prueba pregunta las cuentas hasta que el worker termina.
- **Con «Repetir» mientras el avatar esperaba al worker**, la página decía «Señando…». Ahora dice «Preparando las señas…».
- **Si el worker no carga**, el aviso decía «[object Event]». Ahora dice qué pasó.

Pruebas en `tests/web/segundo_plano.test.mjs`: son 10, y 2 corren con `LSM_ANIMACIONES`. Las dos nuevas comprueban que armar los clips en trozos da exactamente lo mismo, con datos sintéticos y con F. Se pusieron errores a propósito en el armado por trozos (sin la forma del índice, otra mano relajada) y la prueba los atrapa.

#### Queda

- **Con la frase de golpe, la primera seña tarda más que antes** (arriba). Si eso importa, hay dos opciones: apagar los ratos libres en un teléfono lento (`orden: []`), o usar un segundo worker solo para los ratos libres, que gasta más memoria.
- **Con 6× hay pausas a media frase:** el avatar espera la glosa siguiente.
- **Al cargar quedan tareas de 50 a 175 ms** (4× y 6×): leer el JSON, armar el esqueleto y el primer dibujo.
- **El worker guarda su propia copia de los datos:** unos 120 MB más, medido en node.
- **Sin worker, «Repetir»** sigue igual que antes, a propósito.
- **Falta probarlo en un teléfono de verdad:** el worker se frenó a mano y Chrome frena el hilo principal de otra forma.

## P15 · ¿Entrenar también con el canal de enseñanza de LSM? (2026-12-07)

**Pregunta.** El canal (alias B, docs/DATOS.md, P5) da 268 señas de 173 glosas cortadas a mano y
revisadas una por una: una sola persona y casi siempre una repetición por seña, pero trae ejemplos de
las 11 glosas de la validación (NOS-VEMOS 8, GRACIAS 6, las demás 1 o 2). ¿Agregarlo a la receta de hoy
(UAEMex 01–09, ITESO y CICESE, que aprobó P14) hace que la red reconozca mejor a nuestras personas con
webcam?

**Protocolo** (`src/lsm/palabras/experimentos/p15_canal.py`, fijado y aprobado por el equipo antes de
entrenar): el mismo de P14. La base es la variante «cicese» de P14, ya entrenada (se comprobó que las
glosas y las etiquetas sean idénticas); la variante canal agrega las 267 señas del canal cuya glosa ya
está en la red (ESTAR queda fuera). Decide la validación de T5 (p1 y p2, 220 señas, que ya decidieron
P14): pasa si sube al menos 0.02, ninguna persona baja y la prueba de signos por celdas persona × glosa
da p < 0.05; guarda: UAEMex 01–06 no baja más de 0.012.

**Resultado** (`resultados/p15_canal.json`): **no pasa.**

| | base | canal |
|---|---|---|
| validación, top-1 | 0.427 | 0.468 (+0.041) |
| p1 / p2 | | +0.064 / +0.018 |
| celdas que mejoran / empeoran (de 22) | | 4 / 2, p = 0.44 |
| UAEMex 01–06 (guarda) | 0.395 | 0.399 (+0.004) |

Las condiciones (a), (b) y la guarda se cumplen; falla (c): solo 6 de las 22 celdas cambian, y con eso
la prueba no puede distinguir la mejora del azar. Como dice el protocolo, se reporta como «no se
demostró que ayude», no como «no ayuda».

**Diagnóstico (no decide).** En GRACIAS y NOS-VEMOS, las glosas con más señas del canal, el top-1 pasa
de 0.750 a 0.825; en las otras 9, de 0.356 a 0.389. En el dataset propio anterior (500 señas, ya usado
en P12 y P13, por eso no puede decidir) sube de 0.186 a 0.348. Revolver el movimiento sigue sin cambiar
casi nada (0.006–0.009): el canal no hace que la red use el movimiento; lo que cambia es la forma y la
trayectoria. Las dos señales apuntan a que el canal ayuda, pero la validación de dos personas y 11
glosas no tiene la fuerza para demostrarlo. Probarlo otra vez exigiría datos de validación nuevos y
una regla fijada antes; no se puede repetir con estos mismos.

**Nota para no olvidar (acordado con el equipo el 2026-12-07): volver a probar el canal DESPUÉS de la N14.**
Hoy la red recibe las manos repartidas por el seguimiento por continuidad, y en 25 de las 268 señas del
canal (9 %) ese seguimiento pone la mano derecha en el brazo izquierdo: la red aprende de esas señas con
la mano volteada. La N14 (asignación híbrida, PR #44) arregla eso. El orden es: primero el experimento de
la N14 (su regla ya está escrita); si pasa, la receta cambia y entonces se vuelve a preguntar por el canal.
Al revés no sería justo, porque el canal seguiría llegando con las manos confundidas. Y para esa segunda
prueba conviene validación nueva (otras personas grabando, N2): preguntarle dos veces lo mismo a las
mismas sesiones de T5 la va gastando.

## N3 · ¿Cuánto ayuda adaptar, y cuánto nos reconoce la receta de P9? (2026-12-07)

Es medición, no decide la receta. Datos: solo el dataset propio anterior (`datos/secuencias_propias.npz`): p1 con 270
señas de 27 glosas y p2 con 230 de 23 que p1 también grabó; 10 repeticiones seguidas por glosa. No se usó ninguna sesión
p4, ni la validación de T5, ni uaemex-10/11. Los scripts fallan si llega una sesión p4 (uaemex-10/11 se siguen quitando
antes de entrenar). La validación no la puede detectar el código, porque son las mismas personas; por eso los dos JSON
guardan la huella sha256 de cada archivo y las 9 sesiones que entraron (5 de p1 y 4 de p2, hasta el 3 de diciembre).
Ninguna es de las de la validación (p1 el 5 de diciembre, p2 el 6).

Qué glosas se cubren: la lista vigente del grabador (T5, `web/grabar.js`) tiene 39, y las 27 del dataset propio están
todas en ella, así que P4 y P1 cubren 27 de 39. Las 12 restantes (BUENOS-DIAS, BUENAS-TARDES, BUENAS-NOCHES, GRACIAS,
POR-FAVOR, NOS-VEMOS, COMO-PREGUNTA, SORDO, BONITO, ALTO, GORDO y DELGADO) solo están en la validación de T5 (11 de ellas,
según P14) o en p4 (todas menos COMO-PREGUNTA, que tampoco tiene p2, según la bitácora): por eso no se midieron. Las «43
glosas» del pedido eran la lista anterior (`resultados/simulacion_vivo_vocabulario_t5.json`). El dataset propio trae 7 de
ellas, y 26 (NOSOTROS, USTEDES, ELLOS, AYUDAR, BUSCAR, JUGAR, ESCUCHAR, OLVIDAR, HACER, LIMPIAR, CERRAR, ESCRIBIR, LEER,
AMAR, FAMILIA, HERMANA, ESCUELA, CASA, BAÑO, COMIDA, DOCTOR, MAESTRO, HOSPITAL, DIA, SEMANA y LENGUA-DE-SEÑAS) no las ha
grabado nadie del equipo con webcam: para esas no faltan permisos, faltan datos.

**P4: adaptar el modelo de la página** (`p4_adaptacion.py --pagina` → `resultados/p4_adaptacion_pagina.json`). Se volvió
a correr y la curva sale igual que el 3 de diciembre; ahora cuenta también celdas y prueba entre personas. Top-1
compitiendo solo entre las glosas de cada persona (la referencia justa: la adaptación solo ve esas), media de p1 y p2:

| ejemplos por glosa | 0 | 1 | 2 | 5 |
|---|---|---|---|---|
| top-1 entre sus glosas | 0.403 | 0.767 | 0.854 | 0.902 |

- Con 1 ejemplo mejoran 32 de las 50 celdas persona × glosa y empeoran 13 (p < 0.001).
- Adaptando con todas las señas de la **otra** persona, en las 23 glosas que comparten (entre esas glosas): p2 pasa de
  0.426 a 0.752 y p1 de 0.378 a 0.717.
- Las glosas que no se adaptaron **empeoran**: adaptando con p2, las 40 señas de p1 de ABUELO, HERMANO, MAMA y PAPA bajan
  de 0.200 a 0.125 (entre las 280), y el 40 % se contesta con una glosa de p2 (sin adaptar, ninguna). Son 4 celdas de
  una sola persona.

**P1 con la receta de P9** (`p1_reconocimiento.py --recortes --personas` → `resultados/p1_propios_p9.json`). Se entrena
la receta de la página con UAEMex 01–09 (3 extracciones), ITESO y la otra persona propia, y se prueba en la que queda
fuera, entre las 280 glosas. Se compara seña por seña con la misma receta sin nadie del dataset propio (la base de P13):

| | sin webcam al entrenar | con la otra persona |
|---|---|---|
| p1 | 0.204 | 0.622 |
| p2 | 0.213 | 0.713 |

En celdas, 35 de 50 mejoran y ninguna empeora (p < 0.001). Pero la mejora está solo en las glosas que la otra persona
grabó (p1: 0.204 → 0.691); en las 4 que no grabó (ABUELO, HERMANO, MAMA, PAPA), 0.200 → 0.225.

Qué significa: lo que más falta es ver cada glosa hecha con webcam. Al **reentrenar**, una sola persona más que la grabe
sube a otra de ~0.2 a ~0.7 en esa glosa, entre las 280; las glosas que nadie más grabó casi no cambian. Al **adaptar**
con las señas de otra persona, entre las glosas adaptadas sube de 0.38–0.43 a 0.72–0.75, pero las que no se adaptaron
pierden contra las adaptadas. Es lo mismo que vio P14 con el CICESE: la mejora se queda en las glosas que se ven con
webcam. Ojo: son 2 personas, las repeticiones son seguidas (adaptar con la propia persona es optimista) y casi todas las
glosas son meses y días.

Qué se puede comparar: P1 nuevo contra la base de P13, sí (misma receta, mismas 500 señas, 280 glosas). P4 sin adaptar
(0.213 entre 280) es casi lo mismo, pero en 250 de esas señas por semilla. No se comparan con el piloto viejo de P1 y P4
(4 glosas), ni con UAEMex 07–09 (0.309: fotos y otras personas), ni con P14 (la validación de T5, otras glosas). Adaptar
con la otra persona no es lo mismo que reentrenar con ella: entre sus glosas da parecido, pero la página adaptada empuja
las demás hacia las glosas adaptadas; al reentrenar no se vio eso (0.200 → 0.225, también 4 celdas). Los pliegues de UAEMex de P1 no se corrieron: dirían si conviene
entrenar con el dataset propio, y eso es decidir la receta.

Pregunta: ¿por qué adaptar con las señas de la otra persona sirve para separar lo que es «de la persona» de lo que es
«de la cámara»?

## N22 · Curvas de error: ¿en qué situación está la red? (2026-12-07)

Las dos gráficas que pide el curso para diagnosticar una red, hechas para la red de la página
(`resultados/curvas_error.svg`, números en `resultados/curvas_error.json`, código en
`src/lsm/palabras/curvas_error.py`). Solo entrenamiento y validación: la validación son las sesiones de T5
de p1 y p2 (220 señas); la prueba final (p4, UAEMex 10 y 11) no se toca.

### Cómo se leen

- **Error contra época** (unidad 10.1.5): una época es una vuelta completa a los datos de entrenamiento.
  Si la validación llega a un mínimo y luego sube mientras el entrenamiento sigue bajando, es sobreajuste.
  Lo que importa es la validación.
- **Pérdida contra época**: el error solo ve si la primera opción es la correcta; la entropía cruzada
  también castiga equivocarse muy segura.
- **Curva de aprendizaje** (definición 9.3.3.2): el error al final contra el número de señas de
  entrenamiento. La distancia entre las dos líneas es la brecha; si la validación pasa del doble del
  entrenamiento, la brecha es grande y el diagnóstico es sobreajuste (menos capacidad, regularización o más
  datos). Más datos bajan la varianza, no el ruido ni el error de aproximación (observación 9.3.3.4).

### Qué muestran

| | entrenamiento | validación | validación con 10 % de las señas |
|---|---|---|---|
| Red publicada (sin CICESE) | 0.022 | 0.827 | 0.886 |
| Misma receta con el CICESE | 0.010 | 0.573 | 0.777 |

- Las dos redes se aprenden el entrenamiento casi perfecto; la validación queda plana desde la época 14–16.
- La pérdida de validación **sube** mientras su error baja: atina unas cuantas señas más, pero en las que
  falla está cada vez más segura de la seña equivocada.
- Sin CICESE, más fotos del mismo tipo casi no bajan la validación. Con CICESE (video de 12 personas) sí
  baja al crecer los datos. La brecha sigue grande: **sobreajuste**, con un cambio de condiciones (fotos y
  otros videos contra la webcam de la página). Lo que más ayuda son datos de video de muchas personas.
- La cabeza lineal, con un tercio del voto, sola falla todas las señas de validación de la red publicada
  (cada GRU y TCN sola falla entre 77 % y 85 %). Eso se prueba en P17 con reglas fijadas antes.

### Tres preguntas (contestar sin ver el código)

1. ¿Por qué entrenar 40 épocas en vez de 20 no ayudaría?
2. Si la pérdida de validación sube mientras su error baja, ¿qué está pasando con la seguridad de la red?
3. ¿Por qué conseguir 1,000 fotos más como las de UAEMex ayudaría menos que 200 videos de webcam de 10
   personas distintas?

## N23 · Detección de manos en el canal: tapar, acercamiento y limpieza de confusiones (2026-12-07)

`src/lsm/palabras/extraer.py` (`tapar`, `manos_juntas`, el acercamiento y `limpiar_confusiones`) → los `.npz` del canal en
`datos/` (fuera de Git). `src/lsm/palabras/revision_manos.py` → `web/revision_manos/`, que lee la página
`web/revision_manos.html`. Pruebas en `tests/test_canal.py` y `tests/test_revision_manos.py`.

### Pregunta

En el canal de enseñanza (alias B: 268 señas en videos chicos, de 626×360) MediaPipe confunde las manos. A veces ve una sola
cuando hay dos, a veces ve la misma mano dos veces, y a veces una mano sale del otro color unos cuadros. Para el avatar
importa que cada ranura (izquierda en azul, derecha en rojo) siga a **la misma mano** todo el clip. ¿Qué lo arregla, y cómo
se mide sin engañarse?

### Qué se hizo

1. **PIES: tapar un dibujo.** Junto a la persona, el video pone el dibujo de un pie con color de piel. MediaPipe busca máximo
   dos manos, así que el dibujo le quitaba el lugar a la segunda mano real. Ahora el manifiesto pinta esa caja de gris antes
   de MediaPipe (`tapar`) y marca la seña con `manos_juntas`, porque una mano va sobre la otra.
2. **La regla de las «manos encimadas» no se cambió para todo el canal.** `acomodar_manos` junta dos detecciones casi
   encimadas como una sola mano. En las 268 señas, la distancia punto a punto de los pares que junta va de 0.22 a 1.96
   palmas, sin un corte limpio entre «la misma mano dos veces» y «dos manos de verdad». Por eso solo se apaga por seña.
3. **Acercamiento.** Un segundo detector mira, en cada cuadro, la zona de la persona ampliada al doble. Si el cuadro entero
   dio menos de dos manos, se agregan las del acercamiento que no sean una mano ya vista. Se probaron tres tamaños de zona.
4. **Limpieza de confusiones** (`limpiar_confusiones`, el último paso, solo en el canal; `extraer limpiar` la aplica a un
   `.npz` ya extraído). Sigue a cada mano cuadro por cuadro por su posición y su forma. Después:
   - quita las copias (la misma mano en los dos colores) y se queda con la detección más completa;
   - regresa a su color los tramos en que una mano sale del otro color: en medio de su recorrido, hasta 4 cuadros (15 si la
     pose lo apoya), y también al principio o al final;
   - pasa al otro brazo, o quita, una «mano» de hasta 4 cuadros del otro lado del cuerpo;
   - si no puede decidir, quita la mano: el avatar rellena un hueco, pero no arregla una mano en el brazo equivocado.

   No toca las señas `manos_juntas` (PIES).
5. **Una página para mirar** (`web/revision_manos.html`): las cuatro versiones (sin y con acercamiento, cada una sin limpiar
   y limpia) dibujadas cuadro por cuadro, con la línea de tiempo de lo que cambia la limpieza y de lo que queda.

Desde hoy, en el canal la limpieza va **encendida** y el acercamiento **apagado** por omisión. `extraer canal --acercamiento`
lo prende y `--sin-limpieza` apaga la limpieza, para reproducir las versiones de la página.

### Resultados

**PIES** (cuadros con las dos manos): 0 % antes de tapar; 39 % con el dibujo tapado y `manos_juntas`; 86 % si además se usa
el acercamiento.

**Tamaño de la zona del acercamiento** (anchos de hombro a cada lado del centro / arriba de la nariz):

| Zona | PIES con las dos manos | NARIZ |
|---|---|---|
| 1.8 / 1.0 | 79 % | el dibujo de la nariz entra como «mano» |
| **1.2 / 0.6** (la que quedó) | **86 %** | sin mano falsa |
| 0.8 / 0.3 | 61 % (la zona corta la mano) | |

Lo que ayuda es que la zona sea chica: MediaPipe reduce la imagen a su tamaño de entrada de todos modos. AYUDAR casi no
cambia (de 15 % a 18 % de cuadros con dos manos): el puño va sobre la palma y MediaPipe no ve la mano de abajo.

**El porcentaje de cuadros con dos manos engañaba.** Con el acercamiento, 53 señas de dos manos «mejoraban» (CAMIONETA, de
85 % a 100 %), y en todo el canal se pasaba de 26 % a 29 %. La integrante miró los clips: en muchas el acercamiento solo
confundía más las manos. El porcentaje también cuenta la misma mano dibujada dos veces y los cambios de color de pocos
cuadros. Por ejemplo, AYUDAR con acercamiento tiene dos manos en 18 % de los cuadros; después de limpiar, en 2 %, porque eran
copias y pedazos de la misma mano.

**La medida corregida: contar confusiones.** Una confusión son los cuadros seguidos del mismo tipo. Con la primera versión
de la limpieza se contó lo que encontraba:

| | Confusiones | Señas | Copias | Cambios de lado | Apariciones aisladas |
|---|---|---|---|---|---|
| Sin acercamiento | 58 | 35 | 23 | 25 | 10 |
| Con acercamiento | 78 | 43 | 32 | 34 | 12 |

El acercamiento agrega 20 confusiones (+34 %). Diez señas solo tienen confusiones con él (AZUL, CAMIONETA, CARPINTERA,
COLORES, MAESTRO, PANTALÓN, PARED, ROPERO, SOBRINA y TÚ), y en otras suben (CALOR de 1 a 3, BAJO de 4 a 6, BIBLIOTECA de 2 a
5).

Lo que cambia la versión final de la limpieza, la que quedó después de la revisión (encuentra más porque ahora también
arregla el principio y el final de cada recorrido):

| | Grupos | Señas | Cambios de color | Copias | Pedazos quitados para hacer lugar | Quitadas sin lugar | Apariciones quitadas | Cuadros |
|---|---|---|---|---|---|---|---|---|
| Sin acercamiento | 107 | 60 | 75 | 24 | 4 | 3 | 1 | 283 |
| Con acercamiento | 122 | 60 | 75 | 36 | 5 | 3 | 3 | 298 |

Con acercamiento hay más copias (36 contra 24). Los cambios de color son el mismo número (75), pero no son los mismos:
coinciden 56 grupos (misma seña y mismos cuadros) y 19 de cada versión son distintos.

Contar lo que la limpieza cambia no dice qué queda: si se pasan las mismas reglas otra vez, siempre da 0 (una primera
versión de la página decía «N → 0», y eso también engañaba). Por eso se buscan aparte **señales de confusión** que no usan
las reglas de la limpieza: la pose pone la mano en el otro brazo, la misma mano sale en los dos colores, o una mano cambia de
color de un cuadro al siguiente. No es una medida del todo independiente, porque usa la misma pose, y no ve manos falsas del
lado correcto, dibujos ni manos deformes. Una señal es una mano marcada en un cuadro (la misma mano en los dos colores
cuenta una vez), así que un cuadro puede tener más de una.

| Señales que quedan (señales / cuadros / señas) | Sin limpiar | Primera limpieza | Limpieza final |
|---|---|---|---|
| Sin acercamiento | 231 / 179 / 54 | 98 / 89 / 42 | 23 / 23 / 5 |
| Con acercamiento | 294 / 224 / 56 | 113 / 103 / 37 | 35 / 35 / 8 |

Contadas en grupos de cuadros, como en la página: sin acercamiento quedan 5 de 120, y con acercamiento 14 de 148.

**El código.** La limpieza tiene 33 casos inventados en `tests/test_canal.py` (22 se agregaron después de la revisión).
Se probaron 37 cambios a propósito en sus reglas y 35 hacen fallar alguna prueba (los otros 2 son dos protecciones del caso
AYUDAR que se respaldan entre sí). Es
determinista: limpiar dos veces no cambia nada, `procesar` da lo mismo que `limpiar_archivo` en las 268 señas de cada
archivo, CONADIS y CICESE quedan idénticos, y 400 secuencias con cambios al azar no la hacen tronar.

### Lo que se vio a ojo

**Verificación mirando cuadros.** Se dibujaron sobre el video, fuera del repositorio, todos los grupos de cuadros que la
limpieza cambia, en las dos versiones; un grupo igual en las dos se miró una vez. Fueron 124 grupos. De cada uno se miraron
el primer cuadro, el de en medio y el último, sin limpiar y limpios, más el cuadro de antes y el de después. No se miraron
uno por uno los 581 cuadros cambiados.

| Veredicto | Grupos |
|---|---|
| Bien | 113 |
| Dudosos | 7 |
| Manos falsas a las que solo les cambia el color | 4 |

- Dudosos: AUTOBÚS y BARCO (cuadro 25), las manos pegadas; POR-FAVOR (27 a 29), las palmas juntas, y la mano derecha sale 3
  cuadros encima de la izquierda y se quita; BICICLETA (26 y 36, y con acercamiento 36 a 40), desenfoque; AÑO (7), el puño
  en la boca.
- Manos falsas: el dibujo de HACER (3 a 5), el dibujo del pulgar en BIEN (7 y 15), una raya en TÍA (24) y el codo en ROPERO
  (18, con acercamiento).

Los números de cuadro son los de la página (empiezan en 1).

**Las revisiones.** Una primera versión de las reglas borraba manos reales: de 102 cuadros revisados, 18 estaban mal, y en
15 se borraba una mano real que se movía rápido (AVIÓN, PARED, NOS-VEMOS, BICICLETA, BAILAR, BRAZO). Por eso ahora una
aparición solo se quita si está del otro lado del cuerpo, y no se le cree a la pose cuando cruza o junta las muñecas.
Después, una revisión aparte dejó 15 hallazgos: 10 se corrigieron, 3 quedan pendientes en parte y 2 no eran defectos
(confirmaban lo que sí funciona). Además se corrigió lo que el reporte anterior decía de AYUDAR con acercamiento. Los más importantes eran que la limpieza no arreglaba el principio ni el final de un
recorrido, y que en las copias a veces se quedaba la detección deforme (en 29 de 106 copias; ahora en 0 de 140).

**Lo que funcionó:**
- La mano izquierda que sube salía roja hasta que la pose veía su muñeca; ahora sale azul desde el principio (TECHO, MESA,
  PARED, ABRAZAR en los cuadros 3 a 15, LEER, BAILAR en los cuadros 8 a 24).
- REGLA: la mano derecha salía azul con una raya roja junto a la muñeca; ahora queda roja y completa.
- Se respetan los cruces reales (BRAZO, cuadros 25, 40 y 43) y la segunda mano real que encuentra el acercamiento en SEMANA
  (cuadros 19 a 28).
- CALOR: se quitan las copias, y con acercamiento, en el cuadro 4, se queda la mano abierta y no la raya.

**Lo que no funcionó, o no se arregla:**
- AYUDAR: la limpieza regresa a azul la palma izquierda (cuadros 43 a 52) y quita las copias delgadas sobre los dedos, pero
  el puño derecho junto a la cara no se detecta desde el cuadro 39, y el acercamiento casi no ayuda.
- CAMIONETA: con acercamiento salen manos delgadas y deformes en las garras (cuadros 11, 16 y 17). Están en la mano correcta
  y la limpieza no las toca; sí quita la copia del cuadro 19.
- HACER: el dibujo de las manos sale como mano toda la seña, y la mano izquierda real sale roja 16 cuadros. No es de pocos
  cuadros, así que la limpieza no lo ve.
- MERCADO: la «mano» falsa de la barbilla sigue roja casi toda la seña.
- BIEN: el dibujo del pulgar sale como mano; solo le cambia el color.
- AUTOBÚS (cuadros 27 a 30) y BARCO (30 a 35): las manos pegadas cambian de color y no se ve cuál es cuál.
- POR-FAVOR: las palmas juntas (arriba), y el fondo sale como mano en el cuadro 2.
- Manos falsas del lado correcto del cuerpo, que no se quitan: el codo en DOCTOR, la cara en GORDO, el fondo en POR-FAVOR.
  Con la primera versión, la revisión metió a propósito manos falsas de 1 a 4 cuadros del lado contrario, y solo se quitaba
  entre 29 y 42 %: si la otra mano está cerca del centro del cuerpo, no se sabe cuál es cuál y se deja.
- PIES no se toca. Con acercamiento todavía tiene copias (cuadros 2 y 9).

### Cómo abrir la página

```
cd estudiantes/lsm_manos
python3 -m http.server 8000
```

Luego se abre http://localhost:8000/web/revision_manos.html. La página empieza en «Sin acercamiento + limpieza», que es lo
que hoy da la extracción. Con `#PIES` (o `#rAYxfMOwHWU/04`) al final de la dirección abre esa seña. Sin video, dibuja los
puntos sobre un fondo liso. Si los videos están en `datos/crudos/canal_lsm/`, los pone debajo de los puntos: los baja
completos, porque `python3 -m http.server` no deja saltar dentro de un archivo. Para regenerar los datos:
`PYTHONPATH=src .venv/bin/python -m lsm.palabras.revision_manos`, con los cuatro `.npz` de `docs/DATOS.md` (las bases son
las `*_sin_limpiar.npz`, no `datos/secuencias_canal.npz`, que ya sale limpia). Comprueba que cada versión limpia sea la
limpieza de su base y se niega si una base ya está limpia. Para que salgan los mismos archivos hacen falta los videos en
`datos/crudos/canal_lsm/`: sin ellos los tiempos son aproximados (cambian `t0` y `dt` en 66 archivos de seña) y la
página ya no pone el video.

### Qué falta

- Decidir el acercamiento mirando la página; mientras tanto queda apagado. Después de limpiar, las dos versiones se parecen.
  El acercamiento gana en las segundas manos reales que encuentra (SEMANA) y a veces en mejores formas (CALOR, cuadro 4),
  pero trae más copias y las manos deformes de CAMIONETA.
- Tapar en el manifiesto los dibujos de HACER y BIEN, como en PIES, y probar POR-FAVOR con `manos_juntas`.
- MERCADO, las manos falsas del lado correcto, CAMIONETA, AUTOBÚS y BARCO.
- Dos manos reales en espejo que se alternan muy juntas, fuera de PIES: en un caso inventado la izquierda todavía pasa a
  roja. No se probó usar la quiralidad de `manos_3d`.
- Regenerar `modelos/animaciones.json` con los archivos limpios. No se hizo.

Pregunta: si un cambio sube el porcentaje de cuadros con dos manos, ¿qué hay que contar para saber si de verdad mejoró? ¿Y
por qué no sirve volver a pasar las mismas reglas de la limpieza para medir lo que queda?

## N16 · El «no sé» con el CICESE (P5 otra vez, 2026-12-08)

`resultados/p5_no_se_pagina_cicese.json`. El modelo de la página ahora entrena también con el CICESE, así que su «no sé»
(temperatura τ y umbral u) se volvió a calcular con P5 y esa misma receta: los mismos 9 pliegues dejando fuera a una persona
de UAEMex 01–09, y los 9 de señas desconocidas. Lo corrió Bernardo en su computadora con `docs/P5_CICESE_INSTRUCCIONES.md`
(3 h 17 min); la regla ya estaba escrita en el código desde antes, así que solo mandó los números.

Curva ya calibrada (cobertura = cuántas señas contesta; exactitud = cuántas de las contestadas acierta):

| u | cobertura sin → con CICESE | exactitud sin → con CICESE |
|---|---|---|
| 0 | 1.000 → 1.000 | 0.350 → 0.353 |
| 0.25 | 0.488 → 0.476 | 0.527 → 0.525 |
| **0.3** | **0.419 → 0.399** | **0.554 → 0.556** |
| 0.35 | 0.349 → 0.340 | 0.585 → 0.573 |

τ sale igual (1.22). ECE calibrado 0.063 → 0.077; AUROC conocidas contra desconocidas 0.519 → 0.513 (casi azar en las dos).
La regla de operación pide el primer u con exactitud ≥ 0.55 y cobertura ≥ 0.40. En 0.3 la cobertura queda en 0.399: le falta
una décima, ningún otro u cumple, y la regla cae a u = 0. La página trata el 0 como «sin umbral del modelo» y usa su 0.3 de
respaldo (`web/en_vivo.js`), así que se aplicó tal cual y en la página no cambia nada: en T5 (p1 y p2) responde al 85.5 % y
acierta el 46.8 % de las respondidas, igual que con el «no sé» de antes. `revisar_modelo_pagina` ahora mide con ese umbral
efectivo y no con el número del archivo.

Las curvas sin y con CICESE casi no se distinguen: el CICESE subió el top-1 en T5, pero en UAEMex 01–09 la red no quedó ni más
ni menos segura de sí misma. Como la elección usa las mismas personas 01–09 de siempre, sigue faltando medir cobertura y
exactitud con personas nuevas.

Pregunta: si el 0.399 hubiera salido 0.401, la regla habría elegido 0.3 y la página haría exactamente lo mismo. ¿Qué te dice
eso de cuánto pesa una décima de cobertura medida con 9 personas?

## P18 · ¿Entrenar también con las sesiones de p1 y p2 y los canales A, B y C? (2026-12-09)

**Pregunta.** La receta de la página entrena con UAEMex 01–09, ITESO y el CICESE. ¿Reconoce mejor a personas
nuevas con webcam si también entrena con todas las sesiones de `web/grabar.html` de p1 y p2 (760 señas) y con
los canales A (CONADIS, 9), B (265) y C (108)? P15 había probado el canal B solo: subió, pero con 2 personas
de validación no se pudo demostrar.

**Protocolo** (`src/lsm/palabras/experimentos/p18_mas_datos.py`, fijado el 2026-12-08 antes de ver ningún
número y aprobado por Nadia, commit `3fde287`). Base: la receta de hoy. A: base + lo nuevo, contando igual. B:
lo nuevo cuenta un tercio. Valida una validación nueva que ningún modelo había visto: p5–p9 (5 personas
nuevas, 692 señas) y el corpus22 (687), 10 personas con el mismo peso. Una variante pasa si (1) el promedio
sube al menos 0.02, (2) nadie baja más de 0.03, (3) p < 0.025 en las celdas persona × glosa, (4) la guarda
de UAEMex (pliegues 01–06) no baja más de 0.01 y (5) en las glosas de UAEMex sin datos nuevos (92) el top-1
no baja más de 0.02 ni la «preferencia» por las glosas con datos nuevos sube más de 0.05. Lo corrió Nadia en
otra Mac (M4, 16 GB) siguiendo `docs/P18_INSTRUCCIONES.md`: 21 entrenamientos en 2 h 15 min.

**Resultado** (`resultados/p18_mas_datos.json`): **pasan las dos; gana A.**

| | base | A | B |
|---|---|---|---|
| promedio de las 10 personas | 0.444 | **0.725** | 0.707 |
| p5–p9 | 0.30–0.47 | 0.83–0.96 | 0.79–0.92 |
| corpus22 (cambio) | | −0.007 a +0.089 | +0.016 a +0.058 |
| celdas que mejoran / empeoran (de 182) | | 121 / 10 | 116 / 9 |
| guarda de UAEMex | 0.395 | 0.401 | 0.400 |
| vigilante (glosas sin datos nuevos) | 0.369 | 0.375 | 0.361 |
| preferencia por lo nuevo | 0.425 | 0.417 | 0.419 |

Las 5 reglas se cumplen en A y en B; A tiene el promedio más alto por 0.018 (más que el empate de 0.005).

**Cómo leerlo.** La subida es enorme en p5–p9 y pequeña en el corpus22. p5–p9 graban las mismas 32 glosas,
con la misma página y el mismo tipo de webcam que p1 y p2: es justo el uso real de la página, pero dice poco
de las otras ~250 glosas con webcam, que nadie de la validación hace. El vigilante solo las mide con las fotos
de UAEMex, y ahí no hubo daño (ni bajó el acierto ni subió la preferencia). La red memoriza las señas nuevas
de entrenamiento (A acierta 0.99 de las de p1 y p2), pero como la validación también sube, la fila del
diagnóstico es la 1 («ayuda de verdad»), no la 4. La base de la otra Mac da 0.432 en las 220 señas de T5;
el modelo publicado da 0.427 (una seña de diferencia): entrenar en otra computadora da casi lo mismo.

**Un error en la revisión, no en el experimento.** La revisión final de las instrucciones buscaba
«uaemex-10», «uaemex-11», «propio-p4» y «sesion_p4» en todo el texto de la decisión, y el json los nombra
justamente para decir que están reservados. Se comprobó que no se usaron: el código los quita al cargar y se
detiene si queda algo reservado (corrió hasta el final), las listas de personas de cada conjunto no los
traen, ningún archivo de datos tiene sesiones p4 y ninguna seña de validación es copia de una de
entrenamiento. La revisión ahora mira las personas de cada conjunto.

**Falta.** Reentrenar el modelo de la página con la receta A (después del #72), decidir si se vuelve a
calibrar el «no sé» (P5) con esa receta, publicarlo y subirlo al Drive. Para medir las demás glosas con
webcam haría falta una validación con otras palabras.

## N25 · El modelo de la página con la receta A, y su «no sé» (2026-12-09)

**Qué es.** P18 eligió la receta A. N25 arma con ella el modelo que usa la página y calibra su «no sé». Aquí no se
eligió nada: los datos se fijaron en el código antes de entrenar (`experimentos/n25_pagina_a.py`, commit `061960b`).

**Con qué entrena.** Con la receta A (UAEMex 01–09 con sus 3 extracciones, ITESO, CICESE, las 13 sesiones de p1 y p2,
CONADIS y los canales B y C) y también con p5–p9. Regla del curso: la validación sirve para elegir la receta; ya
elegida, el modelo final se reentrena con entrenamiento + validación, porque ningún modelo de pliegue es el que se usa.
El corpus22 no entra (su licencia permite un solo uso). Son 6430 señas de 280 glosas.

**El «no sé».** Las mismas reglas y las mismas 9 personas (UAEMex 01–09) que el P5 con el CICESE; solo cambia con
qué entrena cada pliegue. Lo corrió Nadia en otra Mac (M4): el modelo en 15.6 min y los 18 entrenamientos de P5 en
211 min, a la vez.

| | P5 con la receta de N16 | P5 con la receta A (N25) |
|---|---|---|
| acierta respondiendo a todo (UAEMex 01–09) | 0.353 | 0.366 |
| temperatura | 1.22 | 1.15 |
| en u = 0.3: responde / acierta | 39.9 % / 55.6 % | 41.6 % / 56.7 % |
| umbral que lleva el modelo | 0 (la página usa su 0.3) | 0.3 |
| ECE sin calibrar / calibrado | 0.062 / 0.077 | 0.071 / 0.088 |
| AUROC conocidas contra desconocidas | 0.513 | 0.521 |

La regla operativa pide responder al menos al 40 %. Con la receta de N16 se quedó en 39.9 % y dio umbral 0; ahora
llega a 41.6 % y da 0.3. La página hace lo mismo en los dos casos, porque si el modelo trae 0 usa su 0.3 de respaldo.
Un detalle honesto: calibrar con la temperatura empeoró un poco el ECE en las dos recetas (el τ que se aplica a cada
persona se ajusta con las otras ocho, y las personas de UAEMex se parecen poco entre sí). El «no sé» sigue sin
distinguir bien las glosas que no conoce (AUROC 0.52, casi el azar).

**Revisión.** La página (`web/gru.js` en node) y Python dan la misma glosa en las 220 señas de T5, con una diferencia
máxima de 1e-7 en las probabilidades (`resultados/n25_paridad_pagina.json`). Esas señas ahora entrenan el modelo, así
que ahí no se mide el acierto.

**Lo que ya no se puede medir.** p5–p9 ahora entrenan y el corpus22 ya se usó, así que no queda validación para este
modelo. Lo respalda P18, que midió la receta con 10 personas nuevas (0.444 → 0.725). La cifra limpia será la prueba
final (B1: sesiones p4, UAEMex 10 y 11, D1 18 y 20), una sola vez y al final.

Pregunta: si mañana grabáramos a 3 personas nuevas con la página, ¿podríamos usarlas para medir este modelo? ¿Y para
elegir entre dos recetas nuevas?

## N9 · ¿Cuántas palabras dichas salen con seña? (voz → señas, 2026-12-09)

**Qué es.** La mitad «voz → señas» del traductor no tenía ningún número. El navegador convierte la voz en texto y
`web/texto_a_glosas.js` busca cada palabra en el vocabulario: si la encuentra, el avatar hace la seña; si no, la
deletrea. Aquí se mide cuántas palabras salen con seña, con la transcripción perfecta (no se mide el reconocimiento
de voz).

**Cómo se midió sin hacer trampa.** Se escribieron 60 frases cotidianas antes de mirar el vocabulario y antes de
medir nada (`tests/web/fixtures/frases_voz.json`, commit `1bb7dc6`):
- **40 de desarrollo:** con estas se buscaron los huecos y se corrigieron. Su cifra de después sale optimista.
- **20 reservadas:** lo que debería salir de cada una se escribió a mano antes de correrlas (commit `4a9fecc`), y
  se midieron una sola vez, con el código ya congelado (commit `2e64a14`). Esa es la cifra que se reporta.

Es la misma idea que la validación y la prueba de la red: con lo que se usa para corregir no se puede medir.

**Los 3 huecos de lematización** (en las frases de desarrollo, 7 palabras que se deletreaban teniendo seña):
1. **Plurales** y el posesivo plural: «papás», «tíos», «hermanos», «mis».
2. **Verbos conjugados:** «comimos», y «juegan», donde además la raíz cambia (jueg- → jug-).
3. **Pronombre pegado al verbo:** «ayudarte», «ayudándome» (no salió en las frases, pero es la misma regla).

La regla solo se aplica si la palabra no está tal cual en el vocabulario y solo acepta la forma base si es un sinónimo
que ya existe. Hubo que protegerla: sin una lista de palabras funcionales, «para» salía como PARAR, «entre» como ENTRAR
y «esto» como ESTAR. Las terminaciones cortas se buscan con su acento, para no confundir «calle» con «callé» (CALLAR).

**Resultado** (`resultados/cobertura_voz.json`; «con seña correcta» = la glosa esperada, sobre las palabras que se
señan o deletrean, sin contar artículos ni palabras vacías):

| | desarrollo antes | desarrollo después | **reservadas antes** | **reservadas después** |
|---|---|---|---|---|
| palabras con su seña correcta | 68 / 148 (45.9 %) | 75 / 148 (50.7 %) | 36 / 81 (44.4 %) | **42 / 81 (51.9 %)** |
| tokens iguales a lo esperado | 93.7 % | 98.6 % | 88.5 % | **94.9 %** |
| frases exactas | 33 / 40 | 38 / 40 | 13 / 20 | **16 / 20** |

En las reservadas se arreglaron los 6 huecos de lematización («domingos», «mis», «primos», «estaba», «llorando»,
«comiste») y apareció **1 error nuevo**: «¿A qué hora sales…?» da SAL, porque «sales» también es el plural de sal.
Ese caso ya estaba anotado como riesgo al escribir lo esperado; no se corrigió para no ajustar el código con las reservadas.

**Lo que falta, y no es de lematización:**
- **Ambigüedades:** «quiero» de desear sale AMAR (el de cariño), «hace frío» sale HACER y «cocina» el verbo sale COCINA
  (el cuarto). Palabra por palabra no se pueden resolver: haría falta mirar la frase entera.
- **Palabras sin seña en el vocabulario:** después de N9 quedan 106 palabras deletreadas en las 60 frases, y casi todas
  son de este tipo: «me», «mucho», «vamos», «hoy», «no», «qué», «dónde», «tengo», «hola»… Lo que más ayudaría es tener
  señas para las palabras más frecuentes del habla, no más reglas.
- **De antes de N9:** escrito sin acento, «esta» (demostrativo) sale ESTAR. La voz del navegador sí pone el acento.

Pregunta: si después de ver el error de «sales» lo arregláramos y volviéramos a medir las 20 reservadas, ¿la cifra
de 51.9 % seguiría siendo una medición limpia? ¿Qué haríamos para volver a tener una?

