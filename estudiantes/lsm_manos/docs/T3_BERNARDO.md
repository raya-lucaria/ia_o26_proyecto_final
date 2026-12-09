# T3 · Guía escrita de Bernardo para la defensa

Estas son respuestas de estudio para explicar el proyecto sin abrir el código. Hay que
ensayarlas en voz alta y corregir cualquier frase que Bernardo no pueda justificar. Las
respuestas de los hitos 1–3 ya están en [`NOTAS_ESTUDIO.md`](NOTAS_ESTUDIO.md), sección
«Respuestas de repaso de los hitos 1–3 · Bernardo». Los números siguientes corresponden
a los resultados versionados hasta el 7 de diciembre de 2026; no son una prueba final.

## Hito 4 · Adaptar letras a una persona

1. **¿Por qué usar la misma grabación para adaptar y evaluar infla el resultado?** Sus
   cuadros vecinos comparten fondo, luz, postura, encuadre y hasta gestos casi idénticos.
   La red puede acertar por esa dependencia sin reconocer una grabación nueva. E8 adapta
   con una grabación y evalúa con las otras cuatro de la misma persona.
2. **¿Por qué la última capa es convexa?** Si la representación oculta `r(x)` está fija,
   los logits son `Wr+c` y la entropía cruzada softmax tiene una función de pérdida
   convexa en `W,c` (también con ridge). No necesariamente hay un óptimo único si faltan
   restricciones. Si se cambian las capas ocultas, `r(x;θ)` depende de los pesos mediante
   productos y activaciones; la pérdida conjunta deja de ser convexa.
3. **¿Por qué puede empeorar a quien ya estaba en 0.97?** Hay poco margen de mejora y
   pocos ejemplos de adaptación. Mover la frontera para corregir unos casos puede
   romper aciertos anteriores; el muestreo de una sola grabación añade ruido. El ajuste
   no garantiza mejora individual.

## Hito 5 · GRU y gradiente temporal

1. **Si `z_t=0` siempre, ¿qué aprende?** Por `h_t=(1-z_t)h_{t-1}+z_t h̃_t`, queda
   `h_T=h_0`; con el estado inicial cero, también `h̄=0`. La salida solo puede aprender
   el sesgo `c`, es decir, las frecuencias de clase, y no distingue señas. Si `z_t` es
   exactamente cero, las rutas por la candidata quedan bloqueadas; en una sigmoide real
   se aproxima a cero pero no llega exactamente.
2. **¿Para qué sirven `h_T` y `h̄`?** `h_T` resume el final y puede conservar orden;
   para que `x_1` afecte la pérdida por esa ruta, el gradiente atraviesa hasta `T-1`
   transiciones recurrentes. `h̄=T⁻¹Σh_t` entrega gradiente directamente a cada estado,
   incluido `h_1`, lo que crea una ruta corta para información temprana. Ninguna de las
   dos rutas garantiza que toda la información sobreviva.
3. **¿Por qué adaptar `V,c` es convexo y toda la GRU no?** Con los resúmenes recurrentes
   congelados, `V,c` son una regresión softmax sobre vectores fijos, como en el hito 4.
   Entrenar también las puertas hace que los vectores dependan de productos y funciones
   no lineales de parámetros, y aparecen óptimos locales y puntos silla.

**Derivación que pueden pedir sin código.** Si `d_t=∂L/∂h_t` incluye la contribución del
clasificador y de pasos posteriores, `a_z=W_z x_t+U_z h_{t-1}+b_z`, análogamente para
`a_r`, y `a_h=W_h x_t+U_h(r_t⊙h_{t-1})+b_h`, entonces

```text
dz   = d_t ⊙ (h̃_t - h_{t-1})
da_z = dz ⊙ z_t ⊙ (1-z_t)
da_h = (d_t ⊙ z_t) ⊙ (1-h̃_t²)
da_r = ((U_hᵀ da_h) ⊙ h_{t-1}) ⊙ r_t ⊙ (1-r_t)
∂L/∂h_{t-1} = d_t ⊙ (1-z_t) + U_zᵀ da_z
             + U_rᵀ da_r + (U_hᵀ da_h) ⊙ r_t
```

Al retroceder se suma además la contribución directa de `h̄` a cada `d_t`:
`V_mediaᵀ(ŷ-y)/T`; para `h_T` se suma también `V_finalᵀ(ŷ-y)`. Los gradientes de los
pesos de cada puerta se acumulan en todos los momentos porque comparten parámetros.
[`NOTAS_ESTUDIO.md`](NOTAS_ESTUDIO.md) da la derivación completa y
`tests/test_recurrente.py` la compara con diferencias finitas.

## Hito 6 · Medir errores antes de cambiar el modelo

1. **¿Por qué P6 no mide generalización?** Reutiliza participantes 01–09 ya empleados
   durante el desarrollo. Sirve como diagnóstico pareado para separar errores de
   extracción, segmentación y clasificación; no sustituye personas reservadas.
2. **¿Qué revela la ablación P2?** Al quitar forma, top-1 cae de `0.146` a `0.052`; al
   quitar posición cae a `0.126`. En esas condiciones el modelo depende mucho más de
   forma de mano que de posición. No prueba que el movimiento carezca de información:
   puede faltar en las fotos o no haberlo aprendido la arquitectura.
3. **¿Qué significa AUROC `0.566`?** Si se toma una seña conocida y una desconocida al
   azar, el puntaje de confianza ordena correctamente la conocida el `56.6 %` de las
   veces. `0.5` equivale al azar. Cambiar la temperatura de softmax puede calibrar la
   escala de probabilidades, pero no agrega información que separe ambas clases; no
   resuelve por sí solo este AUROC cercano a `0.5`.
4. **¿Por qué P7 eligió umbral por detección?** P7 corrige un fallo anterior al
   clasificador: MediaPipe pierde manos. La tasa de detección mide directamente ese
   mecanismo. Elegir por acierto de P1 en las mismas personas habría mezclado el efecto
   del detector con errores de la red y gastado más la validación.

## Hito 7 · Geometría y ensamble

1. **¿Por qué ayudan los ángulos?** Para huesos `u,v`, el coseno del ángulo es
   `(u·v)/(‖u‖‖v‖)`. Una rotación rígida preserva productos punto y normas, y una
   escala uniforme cancela en el cociente. La red recibe así una descripción de flexión
   menos sensible a orientación y tamaño entre personas. Una cámara con perspectiva,
   oclusiones y errores de puntos sí puede alterar el ángulo observado.
2. **¿Por qué se puede juntar el ensamble en una capa?** Para cada modelo,
   `log softmax(z_i)=z_i-logΣ_j exp(z_{ij})`. El segundo término es un escalar igual
   para todas las clases. Al sumar con pesos `w_i` y aplicar softmax, todos esos
   escalares se cancelan. Por tanto,
   `softmax(Σ_i w_i log softmax(z_i))=softmax(Σ_i w_i z_i)`.
   Si cada `z_i=V_i r_i+c_i`, la página concatena los resúmenes `r_i` y usa una sola
   matriz de salida con bloques `w_i V_i` y sesgo `Σ_i w_i c_i`. Eso permite adaptar
   la salida del ensamble sin cambiar sus modelos internos.
3. **¿Por qué `0.276` puede ser optimista?** Los tramos de la cabeza lineal se
   eligieron mirando las mismas personas con que se reporta el promedio de P8.
   Seleccionar el mejor entre variantes selecciona también ruido favorable. Para
   estimar la receta fija había que medirla sin volver a elegir tramos en personas
   aparte. P9 registra para P8 fijo `0.211` en 07–09; es menor que `0.276` de 01–09,
   aunque el grupo es pequeño y difícil. El candidato P9, distinto de P8, dio
   `0.309` en esas mismas personas.

## Hito 8 · Confirmación y extracción múltiple

1. **¿Por qué Wilcoxon da `p=0.25` con tres personas?** Incluso si las tres
   diferencias van a favor, bajo signos equiprobables hay `2³=8` patrones; los
   extremos de las dos colas ocupan dos, así que la menor p bilateral exacta es
   `2/8=0.25`. La confirmación no da significancia al 5 %, pero sí muestra que
   una receta congelada mejora en las tres personas 07–09 que no decidieron P9:
   P8 `0.211` frente a P9 `0.309`. Es evidencia fuera de selección, limitada por `n=3`.
2. **¿Por qué dropout invertido no necesita corrección al predecir?** Si se conserva
   una unidad `r` con probabilidad `1-p`, durante entrenamiento se usa
   `r̃=m r/(1-p)`, con `m∈{0,1}`. Entonces
   `E[r̃]=(1-p)r/(1-p)+p·0=r`. Al predecir se usa `r` directamente; multiplicarlo
   otra vez por `1-p` reduciría la activación de forma indebida.
3. **¿Qué ocurre si se ven ambas manos en vivo?** Las extracciones normal y con
   recortes pueden producir puntos iguales o casi iguales. Su promedio se aproxima
   al resumen de una sola extracción: en ese caso no hay una ganancia mecánica por
   promediar en inferencia. El entrenamiento con extracciones distintas aún puede
   hacer al modelo más tolerante a manos faltantes; la magnitud de esa ventaja en
   webcam real se debe medir, no deducir de las fotos.

## N8 · Confusiones y errores del dataset

1. **¿Por qué analizar ~31 mil pares y no solo los 20 peores?** Los 20 se
   escogieron por confusión y entre cinco componentes es fácil hallar alguna
   semejanza llamativa: aun suponiendo componentes independientes, la probabilidad
   de que un par al azar caiga bajo el percentil `0.25` en al menos uno es
   `1-0.75⁵≈0.763`. Los AUC sobre todos los pares comparan pares confundidos con
   no confundidos; revolver glosas sirve de control frente a dependencias entre
   pares. Los AUC medidos (`0.61`–`0.75`) muestran asociación, no causalidad.
2. **¿Qué pasa con fotos idénticas y etiquetas distintas?** El modelo recibe
   exactamente `x` pero se le exige dos salidas. Un clasificador determinista no
   puede acertar ambas. La entropía cruzada mínima para ese `x` asigna a cada
   etiqueta su frecuencia empírica; si son dos ejemplos balanceados, la pérdida
   mínima media es `log 2`, no cero. Entrenar más no recupera información ausente.

## Hito 9 · Segmentación y «no sé»

1. **¿Por qué `0.309` baja a `0.193`?** `0.309` usa cortes exactos y puntos ya
   extraídos; `0.193` deja que la tubería encuentre dónde empieza y termina cada
   seña. Omisiones, señas partidas y fusiones cambian el clip que recibe la red y
   hasta la cantidad de decisiones. La diferencia mide la tubería en esa simulación,
   no una caída aislada de la red ni una prueba con webcam física.
2. **¿Qué demuestra B6 y qué falta?** En el diagnóstico con puntos extraídos,
   la regla nueva bajó el costo de cortes en selección `180→154` y comprobación
   `105→88`; en 05–06 las fusiones bajaron `8→6`. Como 05–06 se habían usado
   antes, la comprobación es exploratoria. Falta medir cortes y acierto completos
   con la cámara real bajo una regla fijada antes de ver esas sesiones.
3. **¿Por qué el umbral `0.30` necesita datos nuevos?** Se escogió mirando 01–09.
   Ajustar y evaluar cobertura y exactitud entre respuestas ahí mismo favorece
   valores de suerte. Hay que congelarlo y contar respuestas, aciertos y rechazos
   en sesiones nuevas de N4, antes y después de adaptación, sin retocarlo con ellas.

## P13 · Lugar y movimiento calculados

**¿Por qué una subida de dos puntos para una de dos personas no basta?** El promedio
webcam `0.208→0.228` esconde que p1 cae `0.007` y p2 sube `0.052` con la variante A.
Las diez repeticiones contiguas de una glosa no son diez personas independientes:
en celdas persona × glosa la evidencia es débil (`9` mejoran, `2` empeoran,
`p=0.36`). Además, UAEMex 01–06 baja `0.405→0.378` y no se ve uso del
movimiento al revolverlo. Incumple la regla fijada; adoptarla por el promedio
sería elegir después de ver los datos.

## P14 · Añadir video de CICESE

**¿Qué datos harían falta para mejorar las glosas sin CICESE?** Video real de esas
glosas, hecho por varias personas independientes, con manos y movimiento visibles
y etiquetas revisadas. Hay que separar personas y sesiones para entrenar,
seleccionar y evaluar; repetir cuadros de las mismas cinco glosas que ya mejoraron
no aporta evidencia para las demás. La mejora de P14 se concentra en sus cinco
glosas compartidas (`0.28→0.87`); las otras seis de la validación quedan alrededor
de `0.08→0.06`. T5 aporta más glosas grabadas con webcam, pero sus tandas de
validación ya se usaron para decidir P14 y no pueden convertirse retroactivamente
en prueba final.

## P15 · Canal de enseñanza

**¿Cómo explicar que suba la media y aun así no pase?** La variante con canal
sube `0.427→0.468` en las 11 glosas de validación y no incumple la guarda de
UAEMex, pero solo cambian seis de 22 celdas persona × glosa (`4` a favor,
`2` en contra; `p=0.44`). La regla exigía `p<0.05`, así que el resultado es
«no se demostró una mejora», no «se demostró que el canal no sirve». La
validación usada ya no sirve para volver a escoger entre variantes; se requieren
sesiones nuevas y la corrección previa de asignación de manos N14 si se prueba
otra receta.

## N3 · Persona frente a cámara

**¿Por qué adaptar con señas de la otra persona ayuda a separarlos?** p1 y p2
grabaron con el mismo tipo de página y formato de puntos, pero son señantes
distintos. Si una capa adaptada con p2 mejora al evaluar a p1 en las mismas
glosas (`0.378→0.717` entre ellas), parte del cambio útil se transfiere entre
personas y es compatible con una corrección del dominio webcam frente a fotos,
no solo con memorizar a p2. No es una separación causal perfecta: comparten
condiciones de captura, repertorio y posiblemente estilo de grabación. Además,
las glosas no adaptadas pueden empeorar (`0.200→0.125` en cuatro celdas de p1).
Para comprobar generalización harían falta más personas y una evaluación nueva.
N3 se midió con el conjunto anterior de 500 señas; las tandas posteriores de T5
no entraron en esos resultados y reconstruir el NPZ local no los cambia.

## Ensayo antes de presentar

- Explicar en dos minutos la diferencia entre **selección**, confirmación 07–09
  y prueba final 10–11, sin llamar «prueba final» al piloto de webcam.
- Derivar en papel `δ=ŷ-y`, la ruta de `h̄` y los cuatro términos que llegan a
  `h_{t-1}`; verificar signos y dimensiones.
- Defender qué mide cada denominador: top-1 con cortes exactos, top-1 tras
  segmentar, cobertura de «no sé» y exactitud solo entre respuestas.
- Identificar una limitación real sin excusas: pocas personas y glosas compartidas,
  repeticiones seguidas, y prueba final reservada. El ensayo oral aún corresponde
  a Bernardo; este documento registra solo la preparación escrita.
