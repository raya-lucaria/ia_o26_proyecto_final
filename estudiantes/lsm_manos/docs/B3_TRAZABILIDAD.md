# B3: procedencia y límites de la evaluación en vivo

Avance del 2026-12-09. El formulario `web/evaluar.html` permite declarar por
intento si había adaptación previa y, opcionalmente, el SHA-256 completo del
modelo y su umbral efectivo. También registra la hora UTC. Son declaraciones
manuales: no demuestran qué modelo corrió en la otra pestaña. Si no se sabe,
se deja desconocido; no se rellena con el modelo que esté instalado después.

Los campos nuevos son aditivos en la exportación versión 1. El analizador
acepta los archivos anteriores y avisa por cada intento sin modelo identificado,
sin declaración de adaptación o con adaptación en la fase «antes». Una nota
antigua que menciona adaptación previa requiere revisión manual. Los intentos
permanecen en las métricas, incluidos los fallidos y los «no sé».

`analizar_vivo.py` guarda las huellas de los JSON originales, rechaza archivos
idénticos duplicados y evita agregar versiones o umbrales declarados distintos.
Para cada persona comprueba que haya al menos 30 glosas diferentes antes y
las mismas glosas y cantidades después. Ese mínimo de cantidad no acredita
independencia ni completa el protocolo: también se necesitan tres señantes,
la lista fijada antes de medir, las frases y las condiciones descritas en
`EVALUACION_HUMANA.md`. No ajustar el umbral con estas sesiones.

## Auditoría del piloto existente

```bash
PYTHONPATH=src .venv/bin/python -m lsm.palabras.analizar_vivo \
  datos/evaluaciones/evaluacion_p1_2026-12-08.json \
  --salida resultados/b3_p1_auditoria_20261209.json
```

El resultado conserva 15 intentos de p1, tres glosas en fase antes, sin fase
después: top-1 0/15, cobertura 10/15 y exactitud entre respuestas 0/10.
No hay modelo declarado y la primera nota menciona adaptación previa.
Ninguna persona cumple los mínimos de cantidad. No se cambió el archivo original
ni se atribuye este piloto al artefacto N16. B3 sigue pendiente de N4.

## Cierre de B3 como mejora parcial (2026-12-09)

La medición en vivo con personas (N4: al menos tres señantes, las mismas 30
glosas antes y después de adaptar) no se hará antes de la entrega. B3 se
**cierra como mejora parcial**: se reporta lo que hay, sin presentarlo como
una medición en vivo que no se hizo.

**Lo que queda en la página.** El modelo N25 publicado (huella `63bfee09`)
trae temperatura 1.15 y umbral 0.3: cuando la confianza calibrada es menor,
la página dice «no sé». Con UAEMex 01–09 dejando una persona fuera
(`resultados/p5_no_se_pagina_a.json`), en u = 0.3 responde al 41.6 % y acierta
el 56.7 % de lo que responde, frente a 36.6 % sin umbral.

**Cómo se eligió el 0.3 (límite).** La regla original de P5 (exactitud ≥ 0.9
con cobertura ≥ 0.2) no se cumple con N25 y daría umbral 0. El 0.3 es un punto
de operación exploratorio (el primero con exactitud ≥ 0.55 y cobertura ≥ 0.40),
elegido con las mismas personas 01–09 con las que se reporta.

**Personas que no se usaron para elegirlo.** La prueba final (B1,
`resultados/b1_prueba_final.json`) mide el «no sé» con el mismo modelo y umbral.
Es descriptivo y no se usa para cambiar el umbral:

| Persona | Top-1 | Responde | Acierta al responder | Fallos convertidos en «no sé» |
|---|---:|---:|---:|---:|
| UAEMex 10 (fotos) | 0.454 | 47.9 % | 60.3 % | 65.2 % |
| UAEMex 11 (fotos) | 0.430 | 55.8 % | 58.3 % | 59.2 % |
| p4 (webcam, 11 glosas) | 0.636 | 92.7 % | 68.6 % | 20.0 % |

Con fotos, el «no sé» evita más de la mitad de los errores a cambio de callar
en casi la mitad de las señas. Con la webcam de p4 casi siempre responde y solo
evita uno de cada cinco errores.

**Lo que no se comprobó (límites que hay que declarar).**

- No hay medición en vivo con personas usando la página: el único registro es
  el piloto p1 de 15 intentos (0/15, sin modelo identificado ni fase después).
  Las cifras de arriba son fuera de línea y no incluyen el segmentador ni la
  adaptación.
- El «no sé» no distingue señas que el modelo no conoce: con señas fuera del
  vocabulario el AUROC es 0.52, casi azar (`p5_no_se_pagina_a.json`).
- No se sabe cuánto cambia el «no sé» después de adaptar a una persona.

**Lo que queda listo para quien lo retome.** `web/evaluar.html` registra modelo,
adaptación previa y fases; `analizar_vivo.py` conserva fallidos y «no sé» y avisa
por sesiones incompletas o mezcladas. El protocolo está en
`EVALUACION_HUMANA.md`. No elegir otro umbral con esas mismas sesiones.
