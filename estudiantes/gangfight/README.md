# GangFight

Juego de combate físico hecho en Unity: hasta cuatro luchadores pelean sobre una plataforma y gana el
último que no se cae. Los rivales de la computadora se entrenaron con inteligencia artificial:
aprendizaje por refuerzo (PPO con ML-Agents, redes con LSTM y la red Jaguar) y un bot evolucionado
con un algoritmo genético.

- Código, entrenamientos, resultados y documentación: <https://github.com/ozycepeda/GangFight>
- **Descargar el juego para Windows (recomendado):**
  <https://github.com/Samirsigno/GangFight/releases/download/entrega-final/GangFight-Windows.zip>.
  Descomprime el zip y abre `GangFight.exe`; no hace falta instalar nada. Es la versión más fluida.
- Versión para jugar en el navegador: <https://israsanchezfal.github.io/gangfight-web/>

## Cómo correrlo

```bash
docker compose up --build
```

Y luego abre <http://localhost:8000>. La primera carga baja el juego (unos 75 MB) y tarda un poco.
Si no responde al teclado, haz clic una vez sobre el juego.

La imagen sirve la versión WebGL del juego, fijada a un commit de
[gangfight-web](https://github.com/israSanchezFal/gangfight-web): el juego corre en tu navegador,
con tu tarjeta gráfica. Hace falta un navegador con WebGL 2 (Chrome, Edge o Firefox recientes).

La versión web es más lenta que la de escritorio. Para jugar fluido, con juego en red y todos los
bots, [descarga el juego para Windows](https://github.com/Samirsigno/GangFight/releases/download/entrega-final/GangFight-Windows.zip).

## Datos y modelos

No usa datos externos: los bots aprendieron peleando dentro del juego. Las redes (ONNX) y los
genomas del algoritmo genético ya vienen dentro del juego compilado.

## Cómo funciona

- **El juego:** Unity con física de PhysX; cada luchador se maneja con 10 controles (moverse,
  saltar, dos manos, brazos, cabezazo y patada).
- **Bots de aprendizaje por refuerzo:** PPO con ML-Agents; observan la pelea y deciden 25 veces
  por segundo.
- **Bot genético:** un bot de reglas con 15 genes base y 8 maniobras (combos con condición de
  disparo) cuyos parámetros evolucionan: población de 32, 16 rondas por individuo (duelos y
  peleas de 3 y 4), selección por torneo, élites, cruce, mutación y nichos de comportamiento.
