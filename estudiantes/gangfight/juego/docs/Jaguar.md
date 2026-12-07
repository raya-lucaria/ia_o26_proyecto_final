# Jaguar, la red que pelea con combos

**En una frase:** Jaguar es una red neuronal que aprendió a pelear jugando cientos de miles de rondas contra sí misma y contra todos los rivales del juego, sin que nadie le dijera qué golpes usar.

Esta página sirve para explicarla de principio a fin. Cada idea dice en qué parte del [curso](https://rayalucaria.org/ia_o26/index.html) y del [Deep Learning Book](https://www.deeplearningbook.org/) (DLB) aparece.

| Resultado final | |
| --- | --- |
| Rondas ganadas, 12,600 rondas nuevas contra 14 rivales | **97.5 %** |
| Contra la CPU difícil | **97.4 %** |
| Contra las mejores redes que ya había | 94–96 % |
| Contra la versión anterior, frente a frente | **62.7 %** |
| Golpes voladores y malabares, en promedio por ronda | 1.1 y 0.6 |
| Cadena de golpes más larga, en promedio por ronda | 9.4 golpes |
| Parámetros | 709,648 |
| Entrenamiento | 444 millones de decisiones, 7 h 24 min en una MacBook Air M4 |
| Física | La de los luchadores de masa (`main` en `affddde`) |

## 1. El problema, con las palabras del curso

| Pieza | En GangFight |
| --- | --- |
| Agente | La red que controla a un luchador |
| Ambiente | La física de Unity y los rivales |
| Observación | 343 números que describen la pelea |
| Acción | Un rumbo (quieto u ocho direcciones) y siete botones, 25 veces por segundo |
| Política π(a\|s) | La red: para cada situación da la probabilidad de cada acción |
| Recompensa | +1 por ganar la ronda, −1 por perderla |
| Retorno | La suma de las recompensas que faltan, con descuento γ = 0.995 |

Es **refuerzo clásico** en el mapa de dos ejes del curso: el estado se ve, pero el modelo no se conoce. Nadie tiene escrita la probabilidad de que un puñetazo noquee, así que hay que aprenderla jugando. [Curso 5.10](https://rayalucaria.org/ia_o26/agentes-ambientes/de-consecuencias-a-refuerzo/index.html) · [Curso 8.4.8](https://rayalucaria.org/ia_o26/markov/lo-que-no-se-ve/hacia-refuerzo/index.html)

## 2. Qué ve

La red no ve la pantalla. Recibe 343 números, los mismos datos que una persona deduce al mirar ([Senses.cs](../Assets/GangFight/Runtime/Senses.cs)):

| Bloque | Números | Qué incluye |
| --- | ---: | --- |
| La pelea | 19 | Escenario, tiempo, muerte súbita y ventilador |
| Yo | 138 | Posición, velocidad, postura, aturdimiento, agarres, golpes en curso, piso y obstáculos alrededor |
| El rival más cercano | 132 | Lo mismo, más qué tan lejos está y quién agarra a quién |
| Otros dos rivales | 34 | Un resumen de cada uno |
| Dos objetos cercanos | 20 | Cajas, cántaros y bloques que se pueden aventar |

**No ve los botones que aprietas**, solo lo que tu luchador ya está haciendo.

### El truco de la simetría

Una pelea girada 90° o vista en un espejo es la misma pelea. Antes de decidir, el mundo se gira y se refleja para que el rival quede siempre en la misma zona, entre «al frente» y «en diagonal a la derecha»:

```text
   8 situaciones en el juego              1 sola situación para la red
      R   R   R
        \ | /                                      | R
      R — yo — R            ───────►               | /
        / | \                                      yo
      R   R   R
```

Con la misma experiencia aprende ocho veces más. Al responder, el rumbo y las manos se regresan al mundo real. `--gf-mode dojo --gf-dojo-check` comprueba que las ocho versiones den los mismos números: la diferencia máxima es 0.000001. *DLB 7.4, aumento de datos, y 9.4, saber previo metido en el modelo.*

## 3. La red

Son dos redes densas con la misma forma. Cada capa multiplica por una matriz de pesos, suma un sesgo y aplica una activación:

```text
343 números → 512 → 512 → 512 → 16 salidas        (actor, 709,648 parámetros)
343 números → 512 → 512 → 512 → 1 salida          (crítico, solo se usa al entrenar)
```

- **Actor.** Nueve salidas pasan por *softmax* y dan la probabilidad de cada rumbo. Las otras siete pasan por una *sigmoide* y dan la probabilidad de apretar cada botón.
- **Crítico.** Da un número: cuánto espera ganar desde esta situación, V(s).
- **Activación.** *Swish*, `z · sigmoide(z)`, una ReLU sin esquina. Es la que ya usaban las redes del equipo.

[La red](https://rayalucaria.org/ia_o26/deep-learning/redes-neuronales/la-red/index.html) y [composición](https://rayalucaria.org/ia_o26/deep-learning/redes-neuronales/composicion/index.html) en el curso · *DLB 6.2.2 (salidas sigmoide y softmax) y 6.3 (activaciones).*

### La inercia de los dedos

Fue el cambio que más ayudó. La red decide 25 veces por segundo. Para cargar a un rival hay que mantener las dos manos apretadas más de medio segundo, o sea unas 15 decisiones seguidas. Si cada botón se sortea aparte, eso casi nunca pasa y la red nunca descubre que sirve.

La solución es sumar a la salida un empujón hacia lo que ya venía haciendo. Por omisión sigue con el mismo rumbo y el mismo agarre, y la red decide **cuándo cambiar**.

| Casi la misma receta, 6 minutos cada una | Decisiones | Gana a los rivales fijos | Gana a la CPU difícil | Remates por ronda |
| --- | ---: | ---: | ---: | ---: |
| Sin inercia | 8.5 M | 61 % | 68 % | 0.27 |
| Con inercia | 6.1 M | **87 %** | **82 %** | 0.51 |

*Curso 8.4.8, explorar frente a explotar · DLB 12.5.1.1.*

## 4. Cómo aprende

Es **iteración de políticas**, el algoritmo de la [clase 3 de Markov](https://rayalucaria.org/ia_o26/markov/decidir/iterar-politicas/index.html), pero con redes en lugar de tablas, porque aquí hay infinitos estados. Cada segundo se repite este ciclo ([entrenar.py](../training/dojo/entrenar.py)):

1. **Jugar.** Más de 200 peleas a la vez. Se guarda qué vio, qué hizo y qué recompensa recibió.
2. **Evaluar la política.** El crítico ajusta V(s) para acercarse a lo que de verdad ganó. Es una regresión con error cuadrático.
3. **Calcular la ventaja.** ¿Salió mejor o peor de lo que esperaba? Es el error de la ecuación de Bellman: `r + γ·V(s') − V(s)`.
4. **Mejorar la política.** El actor sube la probabilidad de las acciones con ventaja positiva y baja la de las negativas.
5. **Repetir** con la política nueva.

El método se llama **PPO**. Su base es REINFORCE, el estimador del gradiente para decisiones al azar. Restar V(s) es la *línea base* que le quita ruido. *DLB 20.9.1.*

### La función que se minimiza

$$L(\theta) = -\underbrace{\mathbb E\big[\min(\rho A,\ \text{recorte}(\rho)\,A)\big]}_{\text{mejorar}} + \tfrac12\underbrace{\mathbb E\big[(V(s)-G)^2\big]}_{\text{evaluar}} - \beta\underbrace{H(\pi)}_{\text{seguir dudando}}$$

- **ρ** es cuánto cambió la probabilidad de la acción: política nueva entre política vieja.
- **A** es la ventaja y **G** el retorno que se observó.
- **recorte(ρ)** deja ρ entre 0.8 y 1.2. Así ningún paso se aleja mucho de la política que juntó los datos.
- **H** es la entropía: cuánto duda la red. Premiarla un poco evita que se case demasiado pronto con un truco.

Es un **lagrangeano**, como el del [curso](https://rayalucaria.org/ia_o26/deep-learning/redes-neuronales/perdida-y-lagrangeano/index.html): mejorar, sujeto a cambiar poco y a no dejar de explorar. β es el multiplicador de esa última restricción. *DLB 4.4 y 7.2.*

Los gradientes salen de la [retropropagación](https://rayalucaria.org/ia_o26/deep-learning/redes-neuronales/retropropagacion/index.html) y los pasos los da **Adam**, escrito a mano en [red.py](../training/dojo/red.py). *DLB 6.5 y 8.5.3.*

## 5. La recompensa

Ganar vale 1 y perder −1. Con solo eso aprendería muy lento, porque la buena noticia llega segundos después de la buena decisión. Por eso recibe un **adelanto** cuando pone al rival en peligro: aturdido, noqueado, cerca del vacío o cargado en brazos.

$$r = \text{peso}\cdot\big(\gamma\,\Phi(s') - \Phi(s)\big),\qquad \Phi = \text{peligro del rival} - \text{mi peligro}$$

**El adelanto se devuelve** si el rival se escapa, así que no hay nada que cosechar.

Varias veces la red encontró un truco que cumplía la recompensa pero no lo que yo quería. Es la *recompensa rota* que advierte el [curso 5.10](https://rayalucaria.org/ia_o26/agentes-ambientes/de-consecuencias-a-refuerzo/index.html). Cada vez se corrigió la señal, no la red:

| Truco que encontró | Cómo se notó | Qué cambié |
| --- | --- | --- |
| Pegar sin terminar la pelea | 30 golpes por ronda y rondas de 30 s | El adelanto que se devuelve, en lugar de premiar cada golpe |
| Esperar quieta a que el otro ataque | 64 % del tiempo quieta ante un rival inmóvil | +0.06 por metro que avanza hacia el rival y un costo por estar lejos |
| Tirarse del escenario abrazada al rival | Solo 10 % de sus victorias eran limpias | Ganar cayendo vale 0.1 en lugar de 1, y caerse cuesta 0.1 extra |
| Saltar a patear sin fijarse en la orilla | Con el premio a los golpes voladores se caía sola en 4.4 % de las rondas contra un muñeco inmóvil | Caerse cuesta 0.3 en lugar de 0.15, y el premio al golpe volador baja de 0.2 a 0.06 durante la fase 10 |

### Premios de estilo

Para que pelee con estilo hay premios chicos que se suman a la victoria. Lo que gana uno se le quita al rival, así que en el autojuego se compensan. Los cuenta el juez del simulador ([Judge.cs](../Assets/GangFight/Runtime/Dojo/Judge.cs)):

| Premio | Cuánto | Cuándo |
| --- | ---: | --- |
| Cadena | 0.08 | Cada golpe que alarga la cadena, del tercero al duodécimo |
| Variedad | 0.05 | Cada tipo de golpe nuevo dentro de la misma cadena: puños, cabezazo, patada |
| Remate | 0.15 | Sacar del escenario a alguien que ella lanzó o noqueó poco antes |
| Golpe volador | 0.2 | Cada patada o cabezazo que conecta después de saltar. En el juego, la patada en el aire se echa para atrás como patada voladora y pega 1.4 veces más fuerte |
| Malabar | 0.1 | Cada golpe a un rival que va por el aire, sin agarrarse de nada y con los pies a medio metro o más del suelo |

Los golpes voladores y los malabares solo cobran las primeras 6 veces de cada ronda. Si no, le convendría patear a un rival noqueado en lugar de terminar la pelea.

## 6. Contra quién entrena

Un rival fijo enseña a ganarle a ese rival y nada más. Jugar contra alguien que también piensa es el tema de la [unidad de juegos](https://rayalucaria.org/ia_o26/juegos/index.html).

- **Autojuego.** Cerca de la mitad de las rondas son contra la versión más reciente de sí misma. Cuando ella mejora, su rival también.
- **Liga.** El resto son versiones anteriores, los bots del juego, los genéticos y las redes que ya tenía el equipo. Los que más le ganan aparecen más seguido.
- **Cazadores.** Son redes que solo entrenan para ganarle a una versión congelada. Encuentran sus puntos débiles y después entran a la liga. *DLB 7.13, entrenamiento adversario: aprender de los casos que te hacen fallar.*
- **Énfasis.** Desde la fase 8 algunos rivales salen 4 veces más (`--enfasis`): las redes V4 y V5, y en la fase 10 también la CPU difícil, la versión publicada antes y el muñeco inmóvil.

## 7. El estilo, con LoRA

Al final la red ganaba rápido, con 4 golpes por ronda. Para que hiciera combos largos sin olvidar cómo ganar usé **LoRA**, lo de la [clase 3 de aprendizaje profundo](https://rayalucaria.org/ia_o26/deep-learning/finetuning-lora/index.html):

$$W = W_0 + \lambda\,\frac{\alpha}{r}\,B A$$

- **W₀** es la red ya entrenada. Queda congelada.
- **A y B** son matrices chicas de rango r = 32. Solo ellas aprenden: 109,792 números, 15 % de la red.
- **El premio** fue +0.12 por cada golpe que alarga la cadena, del tercero al duodécimo.
- **λ** es la perilla del estilo. Con 0 juega la red original y con 1 el adaptador completo.

| Perilla λ | Golpes por ronda | Cadena más larga | Gana en validación |
| ---: | ---: | ---: | ---: |
| 0 | 4.3 | 3.3 | 84.8 % |
| 0.5 | 5.7 | 4.7 | 83.3 % |
| **0.75** | **8.3** | **7.1** | **82.9 %** |
| 1 | 10.6 | 8.8 | 78.1 % |

La regla fue tomar el estilo más alto que no perdiera más de 2 puntos: **λ = 0.75**. En la validación están los cazadores y sus propias versiones anteriores, por eso los porcentajes son más bajos que los del final.

En la fase 6 ese estilo se fundió en los pesos y la red siguió entrenando completa, todavía con premio a las cadenas. Por eso la versión final encadena todavía más golpes que la de λ = 0.75.

### Segunda vez: golpes voladores

En la fase 8 se repitió la receta con otro adaptador de rango 32, ahora con premio a los golpes voladores y a los malabares (sección 5). Validación con la semilla 6503, contra V4, V5, la CPU difícil, Genético grupo y los cazadores E y F:

| Perilla λ | Golpes voladores por ronda | Golpes por ronda | Cadena más larga | Gana en validación |
| ---: | ---: | ---: | ---: | ---: |
| 0 (la fase 7) | 0.73 | 10.1 | 8.5 | 78.6 % |
| 0.5 | 0.95 | 11.3 | 9.3 | 81.4 % |
| **1** | **1.08** | **12.1** | **9.8** | **79.5 %** |
| 1.5 | 1.68 | 16.2 | 12.1 | 72.0 % |

Con la misma regla se eligió **λ = 1**. La perilla también puede pasar de 1: con 1.5 las peleas son espectaculares, con 21 golpes por ronda y cadenas de 16.7 contra la CPU difícil, pero pierde 6.6 puntos. El adaptador se metió en los pesos con `exportar.py --perilla 1 --salida punto.pt`.

### Tercera vez: ya no pasó la regla

La fase 11 puso otra capa sobre la fase 10, con más premio al estilo. Validación con la semilla 6510, ahora también contra el cazador G y el muñeco inmóvil:

| Perilla λ | Golpes voladores | Golpes | Cadena | Gana en validación | Contra el cazador E |
| ---: | ---: | ---: | ---: | ---: | ---: |
| **0 (la fase 10)** | **0.90** | **10.0** | **8.5** | **82.0 %** | **67.6 %** |
| 0.25 | 0.96 | 10.3 | 8.9 | 81.4 % | 56.7 % |
| 0.5 | 1.08 | 10.7 | 9.1 | 79.2 % | 57.8 % |
| 0.75 | 1.27 | 12.0 | 10.1 | 78.8 % | 51.8 % |

Contra V4, V5 y la CPU difícil todas quedan parejas, entre 93 % y 99 %. Pero con cualquier perilla le gana unos 10 puntos menos al cazador E: entre más acrobacias hace, más fácil es encontrarle la falla. Por eso se publicó la fase 10 sin esta capa.

## 8. Bitácora: qué hice, qué pasó y qué cambié

Las fases 1 a 6 se entrenaron el 4 de diciembre de 2026 en una MacBook Air M4 de 16 GB, con la física de `main` en `5018c07`. Las fases 7 a 11 y los cazadores F, G y H se entrenaron el 5 de diciembre con la de `affddde`, que trajo los luchadores de masa. Los datos crudos están en `results/jaguar-2026-12-03/`, que se queda en esta computadora.

| Paso | Qué hice | Qué pasó | Qué decidí |
| --- | --- | --- | --- |
| 1 | Medir lo que había: un torneo de 8,640 rondas entre todas las redes y bots | Las mejores eran `NN_V5_10M` y `NN_V4_10M`, parejas con la CPU del juego | Usarlas como rivales y como punto de comparación |
| 2 | Escribir un simulador propio, el [Dojo](../Assets/GangFight/Runtime/Dojo/DojoRunner.cs) | De unas 960 decisiones por segundo a 37,000 con la Mac libre | Entrenar desde cero con mejores entradas. A los 6 minutos ya le ganaba 81 % a `NN_V5_10M` |
| 3 | Premiar cada golpe | Juntaba golpes y no terminaba | Cambiar el premio por un adelanto. Solo eso no bastó |
| 4 | Inercia de los dedos | De 61 % a 87 % contra los rivales fijos | Dejarla fija |
| 5 | **Fase 1.** Duelos en 9 escenarios. 26 M de decisiones, 27 min | 90 de 90 contra la CPU difícil, pero esperaba quieta | Premiar la iniciativa |
| 6 | **Fase 2.** *Fine-tuning* con iniciativa y peleas de 3 y 4. 62 M, 60 min | 98.9 % contra la CPU difícil, pero se tiraba con el rival | Exigir victorias limpias |
| 7 | **Cazador A** contra la fase 2. 8.5 M, 10 min | Le ganó 66 % | Meterlo en la liga |
| 8 | **Fase 3.** *Fine-tuning* con victorias limpias. 71 M, 70 min | 99.6 % contra la CPU difícil, 99 % limpias, y 76 % contra el cazador A | Buscarle otro punto débil |
| 9 | **Cazadores B y C** contra la fase 3. B: 6 M, 12 min. C partió del cazador A y lo detuve a los 4.5 min, con 2.9 M | B le ganó 71 %. C no pasó de 36 % | Meter a los dos en la liga |
| 10 | **Fase 4.** *Fine-tuning* contra los cazadores. 48 M, 45 min | Le gana 69 % al cazador B y 64 % a la fase 3 | Pasar al estilo |
| 11 | **LoRA, dos intentos que no sirvieron** | Uno casi no cambió nada y el otro se desestabilizó por una tasa de aprendizaje muy alta | Premiar cada golpe de la cadena y frenar los pasos muy grandes |
| 12 | **Fase 5.** LoRA de rango 32. 20 M, 22 min | La cadena pasó de 3.3 a 8.8 golpes con λ = 1 | λ = 0.75 |
| 13 | **Cazador D** contra la versión final. 9.5 M, 12 min | Le ganó 73 % en 900 rondas | Entrenar otra fase con él en la liga |
| 14 | **Fase 6.** Se funde el LoRA en los pesos (λ = 0.75) y se entrena todo otra vez contra los cazadores A, B y D. 33 M, 45 min | Al cazador D le gana 61 %, antes 27 %. Empata con la versión anterior (49 a 51) pero gana más en conjunto: 80.4 % contra 77.0 % en validación. La cadena subió de 6.3 a 8.3 golpes | Es la que se publica |
| 15 | **Cazador E** contra la fase 6. 9.2 M, 12 min | Le ganó 72 % en 900 rondas, casi lo mismo que el D a la versión anterior | Parar aquí: cada cazador nuevo encuentra algo, y la prueba que falta es contra personas |
| 16 | Juntar `main` con los luchadores de masa (#18) y medir otra vez la fase 6 | Ahora los brazos y la cabeza cuelgan sueltos. En validación bajó de 80.4 % a 78.7 %. A la CPU difícil le sigue ganando 97.6 %, pero al cazador D solo 51 %, antes 61 % | Entrenarla con la física nueva |
| 17 | **Fase 7.** *Fine-tuning* de la fase 6 con los luchadores de masa, con la misma receta y la misma liga. 44.7 M, 40 min | En validación gana 79.5 %, contra 78.7 % de la fase 6, y entre ellas empatan: 49.7 % en 900 rondas. Encadena más golpes, 8.6 contra 8.1. Al cazador E, que estaba en su liga, le gana 68 %; la fase 6 le gana 40 % | Es la que se publica. La mejora es pequeña, pero aprendió con la física que se juega |
| 18 | **Contar los movimientos pro.** El juez del simulador cuenta golpes voladores, malabares y, después, caídas solas | La fase 7 conectaba 0.73 golpes voladores y 0.37 malabares por ronda | Premiarlos con LoRA, como las cadenas |
| 19 | **Cazador F** contra la fase 7. 12.1 M, 12 min | Le ganó 78 % en 900 rondas casi sin pegar: se queda lejos, la agarra y la lanza fuera. Con calor 1 en los dos lados, 74 % | Meterlo en la liga. Jugar más al azar no la protege |
| 20 | **Fase 8.** LoRA de rango 32 sobre la fase 7, con premio a golpes voladores y malabares, y V4 y V5 4 veces más seguido. 27 M, 25 min | Con λ = 1, 48 % más golpes voladores y casi el mismo nivel: 79.5 % contra 78.6 %. Al cazador F le gana 48 %, antes 21 % | Meter el adaptador en los pesos con λ = 1 |
| 21 | **Fase 9.** *Fine-tuning* completo contra los cazadores A a F, con los premios de estilo. 54.4 M, 50 min | Más estilo: 1.16 golpes voladores y cadenas de 9.8. Al cazador F le gana 50 %. Pero a la CPU difícil le gana 95.6 %, antes 98.4 %, y pierde 47 a 53 contra la fase 7 | Buscarle el hueco nuevo |
| 22 | **Cazador G** contra la fase 9. 11 M, 12 min. Contar las caídas solas | Le ganó 83 % con la misma idea que el F, pero a la fase 7 solo 50 %. La fase 9 se caía sola en 4.4 % de las rondas contra el muñeco inmóvil; la fase 7, en 0.9 % | Castigar más las caídas y bajar poco a poco el premio a los golpes voladores |
| 23 | **Fase 10.** *Fine-tuning* desde la fase 9. Caer cuesta 0.3, el premio al golpe volador baja de 0.2 a 0.06, y V4, V5, la CPU difícil, la fase 7 y el muñeco salen 4 veces más. 60.5 M, 60 min | Le gana 62.7 % a la fase 7, y en validación 83.3 % contra 80.3 %. A los cazadores F y G les gana 55 % y 56 %, y se cae sola en 0.9 % de las rondas. Pero el estilo casi regresó al de la fase 7: 0.87 golpes voladores | Ponerle otra capa de estilo |
| 24 | **Fase 11.** Otra capa LoRA de rango 32 sobre la fase 10, con premio al golpe volador de 0.3 y al malabar de 0.15. 25.4 M, 25 min | Con λ = 0.75, 41 % más golpes voladores y cadenas de 10.1, pero al cazador E le gana 52 % en lugar de 68 %. Ninguna perilla pasó la regla (sección 7) | Publicar la fase 10 sin esta capa |
| 25 | **Cazadores H y «persona»** contra la fase 10. Las órdenes del segundo tardan 240 ms en cumplirse (`--reflejos 6`), como las de una persona | El H le ganó 72 %, menos que el F (78 %) y el G (83 %) a sus versiones. El de reflejos de persona solo llegó a 2.8 M de decisiones porque la Mac estaba ocupada, y le ganó 8 %. Con 2 M de estudio, los de reflejos de máquina ya ganaban más de la mitad | Publicar la fase 10 |
| 26 | **Prueba final** de la fase 10, semilla 9601 | 97.5 % en 12,600 rondas, igual que la fase 7 contra esos 14 rivales. En el juego, 89 de 90 contra la CPU difícil | — |

## 9. Cómo se eligió y cómo se midió

Es la regla del [curso](https://rayalucaria.org/ia_o26/aprendizaje-maquina/separar-los-datos/entrenamiento-y-prueba/index.html): las decisiones se toman con validación y la prueba se mira una sola vez.

- **Entrenamiento.** Las peleas con las que aprendió.
- **Validación.** Semillas 5001 a 6512. Con ellas elegí la fase, la perilla y el calor, que es qué tanto sortea entre sus opciones.
- **Prueba.** Semilla 9601, que nadie había usado. Se corrió una vez, con la red ya elegida. Las versiones anteriores se probaron aparte: con la física de antes la primera ganó 97.2 % (semilla 9001) y la fase 6, 97.6 % (9301); con los luchadores de masa, la fase 7 ganó 97.4 % (9501).

### Resultado de la prueba

900 rondas por rival en los 9 escenarios. El intervalo es de Wilson al 95 %. [Tabla completa](../training/dojo/resultados/prueba-final.txt)

| Rival | Jaguar gana | Intervalo |
| --- | ---: | ---: |
| MiniZero v3 | 99.7 % | 99.0–99.9 |
| `chase` | 98.9 % | 98.0–99.4 |
| CPU fácil | 98.6 % | 97.5–99.2 |
| `edge` | 98.6 % | 97.5–99.2 |
| Controles al azar | 98.1 % | 97.0–98.8 |
| Muñeco inmóvil | 98.0 % | 96.9–98.7 |
| CPU normal | 97.9 % | 96.7–98.6 |
| OZY_NN 5 M | 97.7 % | 96.5–98.5 |
| Genético grupo | 97.6 % | 96.3–98.4 |
| CPU difícil | **97.4 %** | 96.2–98.3 |
| Genético duelo | 97.2 % | 95.9–98.1 |
| NN 18.86 M | 96.0 % | 94.5–97.1 |
| NN V4 +10 M | **95.6 %** | 94.0–96.7 |
| NN V5 +10 M | **93.7 %** | 91.9–95.1 |

En total ganó 97.5 % de las 12,600 rondas. Por ronda conectó 1.06 golpes voladores y 0.57 malabares, con cadenas de 9.4 golpes, y 97 % de sus victorias fueron limpias. Contra estos 14 rivales queda igual que la fase 7, que ganó 97.4 %. Lo que cambió se ve frente a frente, donde le gana 62.7 % a la fase 7, y contra los cazadores (sección 10). Las validaciones de las fases 7 a 11 están en [validacion-masa.txt](../training/dojo/resultados/validacion-masa.txt) y [validacion-pro.txt](../training/dojo/resultados/validacion-pro.txt).

Dentro del juego, con el ONNX que se juega, ganó **89 de 90** rondas a la CPU difícil y 30 de 36 peleando sola contra tres CPU difíciles a la vez. La fase 7 había ganado 89 y 32; con 36 rondas esa diferencia es ruido. Contra **Recompensa completa**, la red V6 que entró después en #22, ganó 99 de 100 duelos con las reglas de su piloto: Brawl de 45 s en Plataforma y Cenote, desde los dos lados.

## 10. Límites

- **No se ha probado con personas.** Todos los números son contra redes y bots. Reacciona en 40 milésimas de segundo y una persona tarda unas 250. Para acercarse a eso se entrenó un cazador cuyas órdenes tardan 240 ms en cumplirse: con 2.8 millones de decisiones de estudio solo le gana 8 de cada 100 rondas. La misma red de partida, con reflejos de máquina, le gana la mitad. Ese cazador estudió menos que los otros porque la Mac estaba ocupada, así que el número favorece a Jaguar. Falta comprobarlo jugando.
- **Siempre se le puede estudiar.** Un cazador nuevo, con reflejos de máquina y entrenado 12 minutos solo para ganarle a la versión publicada, le gana 72 de cada 100 rondas. A las versiones anteriores sus cazadores les ganaron 78 % y 83 %. Cerrar el hueco de un cazador no cierra los del siguiente, aunque la publicada ya les gana entre 55 % y 60 % a los cazadores E, F y G. Es propio de los juegos donde los dos mueven a la vez, como piedra, papel o tijera: a un jugador que no cambia se le puede encontrar una respuesta.
- **Contra V4 y V5 se quedó en 94–96 %.** Ni sacarlas 4 veces más seguido en las fases 9 y 10 lo movió.
- **Las acrobacias tienen precio.** Cada vez que hace más golpes voladores, los cazadores le ganan más (sección 7). La versión publicada hace 13 % más golpes voladores y 24 % más malabares que la fase 7, no más.
- **Se cae sola en 1.2 % de las rondas.** Su escenario más débil sigue siendo Trajineras, con 94.6 % de victorias.
- **Aprendió la física de los luchadores de masa** (`main` en `affddde`). Si vuelven a cambiar los golpes, los agarres o los brazos, conviene repetir la fase 7 con la física nueva (sección 11).
- **Es una sola corrida**, con una semilla de entrenamiento.

## 11. Cómo repetirlo

Compila el simulador con **GangFight → Compilar → macOS para entrenamiento** y usa el Python del proyecto:

```sh
J=results/jaguar-2026-12-03
E=plataforma,coliseo,azotea,trajineras,templo,cenote,volcan,barranca,itam

# Seguir entrenando la red publicada, por ejemplo 40 minutos después de un cambio de física, como en la fase 7
.venv/bin/python training/dojo/entrenar.py results/jaguar-nueva \
  --desde $J/fase10-final/punto.pt --reiniciar --minutos 40 \
  --escenarios $E --liga $J/cazador-*/cazador*.bin $J/jaguar*.bin --enfasis NN_V4_10M NN_V5_10M brawler:3 \
  --luchadores 2,2,2,2,3,4 --lote 8192 --epocas 3 --espejo 0.35 --ventaja 0.08 \
  --lr 3e-4 --lr-final 1e-4 --entropia 0.006 --entropia-final 0.002 \
  --premios '{"iniciativa":0.06,"lejos":0.05,"variedad":0.05,"cadena":0.08,"remate":0.15,"caida":0.3,"sucia":0.9,"vuelo":0.2,"malabar":0.1}' \
  --premios-final '{"iniciativa":0.03,"lejos":0.02,"cadena":0.05,"vuelo":0.06,"malabar":0.03}'

# Una capa de estilo con LoRA, como la fase 8: solo aprenden A y B
.venv/bin/python training/dojo/entrenar.py results/jaguar-estilo --desde $J/fase10-final/punto.pt --lora 32 --minutos 25 \
  --escenarios $E --liga $J/cazador-*/cazador*.bin $J/jaguar*.bin --enfasis NN_V4_10M NN_V5_10M \
  --luchadores 2,2,2,2,3 --lote 8192 --epocas 4 --freno 0.02 --espejo 0.25 --ventaja 0.15 --lr 1.2e-3 --lr-final 4e-4 \
  --premios '{"iniciativa":0.06,"lejos":0.05,"variedad":0.05,"cadena":0.08,"remate":0.15,"caida":0.3,"sucia":0.9,"vuelo":0.2,"malabar":0.1}'
# Probar perillas en validación y meter la elegida en los pesos
.venv/bin/python training/dojo/exportar.py results/jaguar-estilo/punto.pt --perilla 0.5 --salida results/jaguar-estilo/perilla0.5.bin
.venv/bin/python training/dojo/exportar.py results/jaguar-estilo/punto.pt --perilla 0.5 --salida results/jaguar-base/punto.pt

# Un cazador: 12 minutos solo contra la red congelada. Con --reflejos 6 sus órdenes tardan 240 ms, como las de una persona,
# y en el torneo hay que darle el mismo retraso con --retraso-a 6
.venv/bin/python training/dojo/entrenar.py results/cazador-nuevo --desde $J/fase4/punto.pt --reiniciar --sin-fijos \
  --liga RED.bin --minutos 12 --escenarios $E --luchadores 2 --lote 8192 --epocas 3 --espejo 0 \
  --lr 5e-4 --lr-final 2e-4 --entropia 0.008 --entropia-final 0.002
.venv/bin/python training/dojo/torneo.py results/torneo-cazador --a red:results/cazador-nuevo/liga/ULTIMA.bin --b red:RED.bin \
  --escenarios todos --rondas 900 --calor 0.4 --semilla 6600

# Ponerla en el juego (después hay que compilar)
.venv/bin/python training/dojo/exportar.py results/jaguar-nueva/punto.pt

# Medirla una sola vez, con el calor del juego y una semilla nueva (ya se usaron 9001, 9101, 9301, 9401, 9501 y 9601)
SEMILLA=9701 CALOR=0.4 sh training/dojo/prueba_final.sh results/jaguar-nueva/liga/ULTIMA.bin results/prueba-nueva
```

Los argumentos exactos de cada fase están en `results/jaguar-2026-12-03/*/argumentos.json`. Las semillas de validación ya usadas van de 5001 a 6512. Las pruebas del código son `tests/test_dojo.py`.

## 12. Preguntas que te pueden hacer

**¿Por qué no afinaste una de las redes que ya tenían?** Sus entradas eran otras (526 números en lugar de 343), así que sus pesos no encajaban. Empezando de cero superó a la mejor en 6 minutos. El *fine-tuning* sí se usó, pero entre las fases de Jaguar.

**¿Por qué no minimax o MCTS, si es un juego?** Porque los dos mueven al mismo tiempo, 25 veces por segundo, y en cada turno hay 1,152 acciones posibles (9 rumbos × 2⁷ botones). Ese árbol no cabe. El crítico hace el papel de la [función de evaluación](https://rayalucaria.org/ia_o26/juegos/cuando-no-cabe/cortar-y-evaluar/index.html): estima qué tan buena es una posición sin jugarla hasta el final.

**¿Hace trampa?** No lee tus botones. Su ventaja es que reacciona en 40 milésimas de segundo y nunca se distrae.

**¿Le puede ganar una persona?** Puede pasar, sobre todo si encuentra la jugada de los cazadores: quedarse lejos, esperar a que llegue, agarrarla y lanzarla. Pero esos cazadores tienen reflejos de máquina. Uno con el retraso de una persona, 240 ms, le ganó 8 de cada 100 rondas, aunque estudió menos que los otros. La prueba que falta es jugar.

**¿Cómo sabe qué es una patada voladora?** El juego ya la distingue: una patada que empieza en el aire se echa para atrás y pega 1.4 veces más fuerte. El juez del simulador cuenta cada patada o cabezazo que empezó en el aire y conectó, y le da un premio chico.

**¿Por qué no hace más patadas voladoras?** Porque saltar la expone: en el aire no se puede defender y cerca de la orilla se cae. Con la perilla de estilo en 1.5 hacía más del doble de golpes voladores, pero perdía fuerza y los cazadores le ganaban más. Se publicó la versión que gana más, que hace algunos más que antes.

**¿Cómo sabes que no memorizó las peleas?** Porque la prueba final usó semillas que no vio al entrenar ni al elegir la red.

**¿Qué pasó cuando cambiaron los luchadores?** Los de masa traen brazos y cabeza sueltos, y eso le bajó poco: de 80.4 % a 78.7 % en validación. Con 40 minutos de entrenamiento con esa física subió a 79.5 %, y en la prueba final ganó 97.4 %, casi lo mismo que antes. Es *fine-tuning*: los mismos pesos, ahora con datos del juego nuevo.

**¿Qué fue lo más difícil?** Que ganar mucho no es lo mismo que pelear bien. Dos veces los porcentajes eran casi perfectos y el video mostró un truco feo.

**¿Qué aprendió sola?** Todo lo que hace al pelear. Nadie programó que tras noquear conviene agarrar con las dos manos, alzar y lanzar.

## 13. Mapa: de la idea al curso y al libro

| Idea en Jaguar | Curso | Deep Learning Book |
| --- | --- | --- |
| Agente, política, recompensa y retorno | [5.10](https://rayalucaria.org/ia_o26/agentes-ambientes/de-consecuencias-a-refuerzo/index.html) | 12.5.1.1 |
| V(s) y el error de Bellman | [Bellman](https://rayalucaria.org/ia_o26/markov/decidir/bellman/index.html) | — |
| Evaluar y mejorar la política | [Iterar políticas](https://rayalucaria.org/ia_o26/markov/decidir/iterar-politicas/index.html) | 20.9.1 |
| Explorar frente a explotar | [8.4.8](https://rayalucaria.org/ia_o26/markov/lo-que-no-se-ve/hacia-refuerzo/index.html) | 12.5.1.1 |
| Capas, softmax y sigmoide | [La red](https://rayalucaria.org/ia_o26/deep-learning/redes-neuronales/la-red/index.html) | 6.2 y 6.3 |
| Retropropagación y descenso | [Retropropagación](https://rayalucaria.org/ia_o26/deep-learning/redes-neuronales/retropropagacion/index.html) · [Entrenar](https://rayalucaria.org/ia_o26/deep-learning/redes-neuronales/entrenar/index.html) | 6.5 y 8.5.3 |
| Función con restricciones | [Pérdida y lagrangeano](https://rayalucaria.org/ia_o26/deep-learning/redes-neuronales/perdida-y-lagrangeano/index.html) | 4.4 y 7.2 |
| Aprovechar la simetría | — | 7.4 y 9.4 |
| De fácil a difícil, por fases | — | 8.7.6 |
| *Fine-tuning* y LoRA | [Clase 3](https://rayalucaria.org/ia_o26/deep-learning/finetuning-lora/index.html) | 15.2 |
| Rivales que buscan tus fallas | [Juegos](https://rayalucaria.org/ia_o26/juegos/index.html) | 7.13 |
| Validación y prueba | [Entrenamiento y prueba](https://rayalucaria.org/ia_o26/aprendizaje-maquina/separar-los-datos/entrenamiento-y-prueba/index.html) | 5.3 |
