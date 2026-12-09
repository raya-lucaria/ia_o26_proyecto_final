# Aprendizajes de Genevieve para otros sistemas agénticos con auto-mejora

Escrito el 9 de noviembre de 2026, después de los Pasos 0–42. Sirve como base para preguntas generales sobre sistemas agénticos que se mejoran a sí mismos (*recursive self-improvement*, RSI). No está atado al código de Genevieve.

## 1. Qué se construyó (contexto mínimo)

- **Genevieve:** una PWA de tesis (ITAM) para artistas. Analiza su material y sus métricas, propone un calendario y ediciones, y **nunca publica sin su aprobación**. Está en producción en meetgenevieve.com (AWS EC2, Docker).
- **Harness propio** (`harness.py`, Paso 11). Controla al modelo con:
  - una allowlist de herramientas que depende del nivel de autonomía;
  - precondiciones, por ejemplo mirar el material antes de editarlo;
  - topes de respuestas, llamadas y fallos;
  - una traza JSONL de solo agregar.
- **Guardrails deterministas** (Paso 5):
  - los límites "duros" bloquean y los "suaves" advierten;
  - las cifras que cita el modelo se vuelven a calcular con los datos reales (antialucinación);
  - un límite que no se puede comprobar en código se manda a revisión humana.
- **Auto-mejora en modo seguro** (Paso 33, `tuning.py` y `self_improve.py`):
  1. Genevieve mide su calidad de edición de color con un banco fijo.
  2. Busca mejores parámetros por coordenadas.
  3. Una compuerta de no regresión filtra las propuestas.
  4. La creadora aprueba y la versión aprobada es la base de la siguiente búsqueda.
- **Personalización explícita** (Paso 28). Cuando la artista rechaza algo con un motivo, ese motivo se vuelve una *sugerencia* de regla. Solo cuando ella la confirma se convierte en regla. Las reglas son legibles y se pueden borrar; no se usan pesos ocultos.
- **Pregunta de tesis:** ¿cómo cambian el cumplimiento de los límites y la personalización al aumentar la autonomía, con y sin verificación determinista? Es un diseño 2×2 computacional.

## 2. Principios de diseño de la auto-mejora que funcionaron

1. **Cambiar datos, no código.** La búsqueda solo mueve números dentro de topes escritos en el código, que ella misma no puede tocar. Incluso el peor valor permitido sigue siendo aceptable. El riesgo queda acotado *por construcción*.
2. **Banco con verdad conocida.** Se parte de escenas limpias y se estropean a propósito, así que el error se puede medir. Las semillas fijas lo hacen determinista. Corre en ~7 s, sin costo ni LLM.
3. **Casos protegidos contra Goodhart.** El banco incluye ejemplos que *no deben cambiar* (blanco y negro intencional, luz roja de escenario). La primera compuerta aceptó una "mejora" que empeoraba 13 % el escenario rojo; se cerró ese hueco con estos casos. **Lección:** sin casos protegidos, el optimizador aprende a "corregir" la intención humana.
4. **La compuerta mira cada caso, no el promedio.** Para pasar, el error total debe bajar ≥ 2 %, ningún caso puede empeorar más de 10 % y los casos protegidos no más de 2 %. Cada paso se compara contra la versión *activa*, para que muchos pasos pequeños no acumulen una regresión.
5. **Propuestas viejas no se aprueban.** Si la versión activa cambió, la propuesta se vuelve a medir. Así nadie aprueba a ciegas sobre una base distinta.
6. **Versiones inmutables y vuelta atrás.** Cada aprobación crea una versión completa con quién la aprobó y por qué. Se puede volver a cualquier versión o a los valores de fábrica, y descartar una propuesta la deja en el historial.
7. **Humano en la compuerta final.** El banco es una aproximación al gusto, no el gusto. Optimizar las aprobaciones reales de las artistas se descartó: son pocas decisiones, mucho ruido, y usaría sus datos.
8. **Las señales de uso son agregadas y no leen contenido.** Se cuentan los estados de los trabajos de 30 días. El siguiente paso es convertir los fallos frecuentes en casos *sintéticos* nuevos para el banco.

## 3. Aprendizajes operativos (de agente trabajando en un sistema real)

1. **Que las pruebas pasen no significa que funcione en el mundo.**
   - Hubo 235 pruebas verdes y el reel no se reproducía en el iPhone. La causa: el nivel H.264 era 6.1, porque una superposición perdía los fps y libx264 asumió 1000 fps.
   - Las fuentes no cargaban en producción por un MIME `.woff2` faltante.
   - **Patrón:** cada fallo real se convierte en una prueba de regresión (`_nivel_h264` con un tope de 4.2). Es el mismo mecanismo que hace crecer el banco de RSI.
2. **Verifica el efecto, no el comando.** `level=4.0` produjo nivel 4 y no 40; solo leer los bytes del archivo lo reveló. El navegador seguía usando un sprite viejo; se resolvió versionando la URL con un hash del contenido.
3. **Interpretar mal una instrucción puede dejar el sistema en un estado inseguro.**
   - "Mueve la regla temporal" se leyó como "cambia la IP guardada", y el puerto 22 quedó abierto.
   - La regla real: abrir solo durante el despliegue, revocar justo después y verificar que solo queden 80 y 443.
   - **Lección:** cuando una acción abre superficie de ataque, el cierre forma parte de la misma acción, y se comprueba al final.
4. **Las correcciones del usuario se guardan como memoria con su porqué.** Un archivo por hecho, con "Why / How to apply". Así la siguiente sesión no repite el error. Es auto-mejora del propio agente, también legible y editable por la persona.
5. **Los clasificadores de permisos son compuertas externas útiles.** Bloquearon agregar una segunda IP sin un OK explícito. La respuesta correcta fue pedir permiso o cambiar de técnica (una sola conexión SSH multiplexada), no rodear la compuerta.
6. **Los secretos nunca pasan por el agente.** La persona escribió la App secret de Meta en un prompt oculto (`read -rsp`) en el servidor, y el script se borró después. El agente nunca la vio.
7. **No hacer commit con una prueba roja.** Pasó una vez (un texto en minúsculas) y hubo que corregirlo con un amend. Correr la suite completa antes de cada commit es parte de la compuerta.
8. **Los permisos de plataformas externas tienen su propio "modo desarrollo".** Una app de Meta sin publicar solo funciona para cuentas con un rol en la app. "App not active" no era un bug del código, sino la cuenta equivocada. **Lección:** separa los errores de tu sistema de las reglas del ecosistema antes de cambiar código.
9. **Menos texto, misma transparencia.** Divulgación progresiva: una frase, chips y "Ver por qué" plegado. Transparencia que nadie lee no protege a nadie.

## 4. Mapa a la literatura y preguntas abiertas

- **Goodhart, *reward hacking* y *specification gaming*:** casos protegidos y compuerta por caso.
- **Optimización segura y regiones de confianza:** topes fijos y pasos contra la versión activa.
- **Corrigibilidad y supervisión escalable:** humano en la compuerta, vuelta atrás y propuestas que caducan.
- **Pregunta abierta:** cómo extender el patrón a mejoras que *sí* cambian código o prompts sin perder la acotación (por ejemplo, un sandbox, pruebas de propiedades, un evaluador independiente o una compuerta por capacidades).
- **Pregunta abierta:** cuándo el banco sintético deja de representar la realidad (deriva) y cómo detectarlo sin usar datos privados.
- **Pregunta abierta:** cuánta autonomía se puede dar al optimizador cuando la verificación determinista solo cubre una parte del objetivo.
