# Evaluación de NN V4 y NN V5 con objetos

El supervisor guarda `evaluation/plan.json` antes de iniciar el entrenamiento nocturno. El plan fija los hitos 0, 2, 5 y 10 M, las 50 semillas, los dos lados y las colocaciones reservadas de Cenote. Los rivales de evaluación son CPU difícil y Genético duelo. La NN de 16,86 M se prueba en Cenote con las mismas condiciones. La escena del vídeo a 5 M también queda fijada en ese archivo.

## Preparar el ejecutable de evaluación

Usa un proyecto Unity aislado con la misma revisión y física que el entrenamiento, más el código de captura `--gf-frame-dir`. Conserva el proyecto y el ejecutable de entrenamiento. Una sola compilación de evaluación puede contener ambos ONNX de cada hito y la referencia. Desde el repositorio define `object_run` como la ruta absoluta de la corrida y `eval_project` como la ruta absoluta del proyecto aislado con `Assets`, `Packages` y `ProjectSettings`.

```sh
python3 training/evaluation/object_input.py stage-models \
  --run "$object_run" --project "$eval_project" \
  --manifest "$object_run/evaluation/models.json"

unity="$HOME/Applications/Unity/Hub/Editor/6000.3.18f1/Unity.app/Contents/MacOS/Unity"
"$unity" -batchmode -nographics -quit -projectPath "$eval_project" \
  -buildTarget OSXUniversal -executeMethod GangFight.Editor.BuildGangFight.MacTraining \
  -logFile "$object_run/evaluation/build.log"

eval_player="$eval_project/builds/macOS-training/GangFight.app/Contents/MacOS/GangFight"
python3 training/evaluation/object_input.py run \
  --plan "$object_run/evaluation/plan.json" \
  --models "$object_run/evaluation/models.json" \
  --player "$eval_player" --output "$object_run/evaluation/resultados"
```

La prueba completa ejecuta **3.600 rondas**. Para evaluar un subconjunto, pasa el mismo `--milestones` a `stage-models` y `run`, con un manifiesto y directorio de salida propios. Mantén fijo el protocolo de la corrida para que el diagnóstico de 2 M sea comparable con el resultado de 5 M. La salida registra el hash del binario, el código del juego y los recursos compilados. Si repites exactamente un comando interrumpido, el evaluador reutiliza las rondas verificadas y guarda los nuevos intentos por separado.

## Medidas de objetos

- **Acercamiento.** Se cuenta una vez por objeto y luchador en la ronda si el centro queda a 1,1 m en el plano y a 0,85 m en altura. La arena registra posiciones de objetos cada cinco pasos de física.
- **Oportunidad.** Es un acercamiento con el objeto libre, o un agarre efectivo de un objeto que estaba libre justo antes. La tasa divide las oportunidades aprovechadas entre las oportunidades registradas. Los agarres y los objetos distintos agarrados se conservan también como conteos propios.
- **Lanzamiento e impacto.** Se cuenta la liberación deliberada que arma una trayectoria de impacto. Un mismo lanzamiento puede producir varios impactos. La tasa usa lanzamientos con al menos un impacto sobre todos los lanzamientos. Los KO por objeto se cuentan por separado. Con menos de 20 lanzamientos en una rama o menos de 10 lanzamientos con impacto entre las dos, el informe indica que la muestra es insuficiente para juzgar puntería.
- **Cambio de ruta.** En el hito de 10 M contra CPU difícil se mueve solo la caja de Cenote. Los dos modelos salen del mismo lugar con la misma colocación de los otros objetos. Se proyecta cuánto cambió la ruta del luchador a los 2 s en la dirección del movimiento de la caja. El informe cuenta los pares observables y remuestrea por semilla para comparar las ramas.
- **Victorias.** Un intervalo al 95 % sobre V5 menos V4 se calcula por semilla, manteniendo ambos lados juntos. En Plataforma se contrasta el margen de pérdida de 5 puntos porcentuales. En Cenote se contrasta una mejora de 5 puntos. La incertidumbre puede dejar indeterminada la conclusión con 50 semillas.

Los CSV enlazan cada ronda con su JSONL nativo. Cada JSONL guarda las trayectorias, el resultado y los eventos de objetos con sus identificadores.

## Vídeo comparativo

Desde el repositorio y con el ejecutable de evaluación que admite captura, ejecuta lo siguiente después de completar las dos ramas. Se conserva la pareja prefijada en Cenote a 5 M, con el mismo rival, semilla, lado y colocación. El MP4 H.264 usa las dos capturas reales de Unity. En el JSON contiguo quedan los resultados y la comparación con las rondas headless de la misma escena.

```sh
python3 training/evaluation/object_input.py capture \
  --plan "$object_run/evaluation/plan.json" --player "$eval_player" \
  --results "$object_run/evaluation/resultados" \
  --output trainig_record/nn-v4-v5_05M_cenote_comparativa.mp4
```
