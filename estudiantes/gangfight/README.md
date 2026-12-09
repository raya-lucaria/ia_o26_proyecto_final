# GangFight

Juego de combate físico hecho en Unity: hasta cuatro luchadores pelean sobre una plataforma y gana el
último que no se cae. Los rivales de la computadora se entrenaron con inteligencia artificial:
aprendizaje por refuerzo (PPO con ML-Agents, redes con LSTM y la red Jaguar), AlphaTemp (una red de
la línea MiniZero/Albatross que estima cómo juega su rival) y un bot evolucionado con un algoritmo
genético.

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
- **Jaguar:** red entrenada con PPO y autojuego en un simulador propio del juego (Dojo), con
  PyTorch y sin ML-Agents.
- **AlphaTemp:** red de la línea MiniZero/Albatross; estima cómo juega su rival a partir de sus
  últimas acciones y ajusta su respuesta.
- **Bot genético:** un bot de reglas con 15 genes base y 8 maniobras (combos con condición de
  disparo) cuyos parámetros evolucionan: población de 32, 16 rondas por individuo (duelos y
  peleas de 3 y 4), selección por torneo, élites, cruce, mutación y nichos de comportamiento.

## Quién hizo qué

| Integrante | Qué hizo |
| --- | --- |
| [Samirsigno](https://github.com/Samirsigno) | El bot genético: reglas con genes evolucionados, en duelo y en grupo (Genético grupo, S46 y S48). También la versión para Windows y el PR de la entrega. |
| [israSanchezFal](https://github.com/israSanchezFal) | El juego jugable: luchadores, física de pelea, escenarios, interfaz, sonido, mandos, juego en red y la versión web de la demo. También la red Jaguar y su simulador de entrenamiento (Dojo). |
| [ozycepeda](https://github.com/ozycepeda) | El repositorio base, las redes PPO con ML-Agents (en el juego, Treashure hunter) y los experimentos con objetos y recompensas. |
| [parisschool](https://github.com/parisschool) | MiniZero y Albatross: planificación con búsqueda y modelado del rival, hasta AlphaTemp. También el primer soporte para mandos y los controles de mando por defecto. |
