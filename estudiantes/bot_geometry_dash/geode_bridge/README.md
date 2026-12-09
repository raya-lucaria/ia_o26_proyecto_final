# GD RL Bridge (`geode_bridge`)

## Configuración de la versión final — Adaptive V4.2

La versión final utiliza el protocolo `strict_protocol_v1`, con identificación de intentos, validación de las transiciones y reinicios explícitos desde Python.

El puente debe compilarse utilizando el SDK Geode 6.1.0 para Geometry Dash 2.2091 en Windows.

Para ejecutar Adaptive V4.2, configurar el puente de la siguiente manera:

- Enable Bridge: ON.
- Synchronous Step Mode: ON.
- Instant Auto-Restart: OFF.
- TCP Port: 5555.
- Time Scale: 1.0.
- Lookahead Range: 600.
- Max Objects: 24.

Las instrucciones de entrenamiento PPO que aparecen en las secciones anteriores del desarrollo corresponden a versiones históricas del proyecto. Para ejecutar la versión final, utilizar `train_portable.ps1` y `eval_portable.ps1` desde la carpeta principal.

El entrenamiento debe realizarse exclusivamente en niveles locales y en un entorno offline.

No utilizar el protocolo anterior con el entrenador Adaptive V4.2.

A Geode C++ mod and Python interface that connects **Geometry Dash 2.2091 (Windows)** to the RL and imitation-learning pipeline in `estudiantes/bot_geometry_dash/`.

> **Offline / Ethical Use Only:** Run training exclusively on an **offline / local account** (or Steam Offline Mode) on local or unrated/editor levels so no automated runs are submitted to leaderboards or stats.

---

## 1. Architecture & How It Integrates with the Repo

```text
  Geometry Dash 2.2091 (Windows)
  └── geode_bridge (C++ mod inside PlayLayer / GJBaseGameLayer)
         │
         │  TCP localhost:5555 (newline-delimited JSON, TCP_NODELAY)
         ▼
  gd_bridge.py
  ├── GDBridgeClient          -> raw TCP send/recv
  └── encode_observation()    -> 280-float observation vector (OBS_DIM = 280)
         ▲
         │  shared 280-dim obs & binary action (0 = release, 1 = hold)
         ├──────────────────────────────────────┐
         │                                      │
  gd_env.py: GDRealEnv                   gd_env.py: GDSimEnv
  (live Geometry Dash)                   (wraps gd_modos.py: SimuladorModos)
         │                                      │
         └──────────────┬───────────────────────┘
                        ▼
               train_rl.py (PyTorch)
               ├── Phase 2: Behavioral Cloning from SimuladorModos.resolver()
               └── Phase 3: PPO fine-tuning (sim or live GD)
```

### File Map
| Component | File | Purpose |
|---|---|---|
| Geode mod metadata & settings | `geode_bridge/mod.json` | Targets Windows GD `2.2091`, defines TCP port, sync, speed scale, lookahead |
| Geode CMake config | `geode_bridge/CMakeLists.txt` | Builds `gd_rl_bridge` shared library and packages `.geode` mod |
| Geode C++ hooks & TCP server | `geode_bridge/src/main.cpp` | Reads `m_player1` + `m_objects`, streams JSON frames, injects `handleButton` |
| Python TCP client & encoder | `../gd_bridge.py` | `GDBridgeClient` and `encode_observation()` (`OBS_DIM = 280`) |
| Unified Gym environments | `../gd_env.py` | `GDRealEnv` (real game) and `GDSimEnv` (simulator) with matching spaces |
| Connection & telemetry tool | `../bridge_check.py` | Smoke-tests live GD connection and records real trajectories (`datos/*.jsonl`) |
| Training pipeline | `../train_rl.py` | Behavioral Cloning warmstart + PPO training in sim or real GD |
| Protocol & env unit tests | `../test_gd_bridge.py` | Tests encoder, `GDSimEnv`, and `GDRealEnv` over localhost TCP |

---

## 2. Windows Prerequisites

1. **Geometry Dash `2.2091`** (Steam) — launch in **Steam Offline Mode** or logged out / offline account.
2. **Geode Loader** installed into your Geometry Dash directory (<https://geode-sdk.org/>).
3. **Geode CLI** (`geode` on `PATH`) and **Geode SDK** (`GEODE_SDK` environment variable set to the SDK folder).
4. **Visual Studio 2022** with **Desktop development with C++** (MSVC + CMake + Ninja/MSBuild).
5. **Python 3.10+** on Windows with GPU/CPU dependencies from `../requirements-rl.txt`.

---

## 3. Building & Installing the Geode Mod (Windows)

From PowerShell on the Windows training machine:

```powershell
cd estudiantes\bot_geometry_dash\geode_bridge
geode build
```

If your `GEODE_SDK` and Geode installation path are configured, `geode build` compiles `gd_rl_bridge` and outputs/installs the `.geode` package into your Geometry Dash `geode/mods` directory (confirm in Geode's in-game **Installed Mods** menu that **GD RL Bridge** `v0.1.0` appears).

If you prefer manual CMake:

```powershell
cmake -B build -G Ninja
cmake --build build --config Release
```

Then copy the generated `.geode` file from `build/` into `<Geometry Dash folder>\geode\mods\`. (`geode_bridge/build/` and `*.geode` are already ignored in `.gitignore`.)

### Mod Settings (`mod.json`)
You can tune these in-game from **Geode → GD RL Bridge → Settings**:

| Setting | Default | Meaning |
|---|---|---|
| `enabled` | `true` | Enables the TCP bridge inside `PlayLayer`. |
| `port` | `5555` | Localhost TCP port (`127.0.0.1:5555`). |
| `sync_mode` | `true` | Pauses each physics update up to `250 ms` waiting for Python's action (recommended for RL so no frames are dropped). Set to `false` for passive observation/recording. |
| `speed_scale` | `1.0` | Multiplies `dt` per frame (`0.1` to `20.0`). Raise above `1.0` during RL training to speed up rollouts. |
| `auto_restart` | `true` | Immediately calls `PlayLayer::resetLevel()` when `dead` or `won` is reported, skipping death-screen delays. |
| `lookahead_range` | `600.0` | Horizontal distance ahead of `m_player1` (in GD units) to scan `m_objects`. |
| `max_objects` | `24` | Maximum nearest non-decorative objects emitted per frame. |

---

## 4. Python Environment Setup (Windows)

Create a virtual environment inside `estudiantes\bot_geometry_dash` (`.venv/` is ignored by `.gitignore` and must never be committed):

```powershell
cd estudiantes\bot_geometry_dash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-rl.txt
```

If you have an NVIDIA GPU and want CUDA-accelerated PyTorch, install the CUDA wheel matching your driver from <https://pytorch.org/get-started/locally/> before or instead of CPU `torch`.

---

## 5. Step-by-Step: Verify the Bridge Before Training

1. Launch **Geometry Dash** (in Offline Mode) and open any level (start with a simple linear level like *Stereo Madness* or a custom editor test level).
2. Run `bridge_check.py` from Python:

   ```powershell
   python bridge_check.py --steps 300 --pattern pulse --log datos\trace.jsonl
   ```

3. Expected behavior:
   * Python prints `Connected! Waiting for frames inside PlayLayer...`
   * Every 30 frames (and on deaths/wins), it logs `x`, `y`, `vy`, `mode`, `objs`, `obs_dim=280`, `pct`, `dead`.
   * With `--pattern pulse`, the player periodically jumps in-game.
   * When the player crashes, `auto_restart` restarts the attempt immediately.
   * Telemetry is saved to `datos\trace.jsonl` (git-ignored) so you can inspect real GD coordinates, velocities, and hitboxes.

---

## 6. Start Training (Imitation + Live RL)

### Step A — Pre-train in the Simulator (Fast, Safe Warmstart)
Use Phase 1's exact solver (`SimuladorModos.resolver()` in `gd_modos.py`) to generate expert trajectories, warmstart the policy with Behavioral Cloning, and run initial PPO updates in `GDSimEnv`:

```powershell
python train_rl.py --env sim --bc-epochs 15 --updates 100 --save modelos\ppo_gd.pt
```

### Step B — Fine-tune on Real Geometry Dash
Keep Geometry Dash open inside the target level (with `sync_mode = true` and `auto_restart = true`), then attach PPO directly to `GDRealEnv`:

```powershell
python train_rl.py --env real --bc-epochs 0 --load modelos\ppo_gd.pt --updates 200 --rollout-steps 1024 --save modelos\ppo_gd_real.pt
```

To train from scratch directly in real GD without simulator warmstart:

```powershell
python train_rl.py --env real --bc-epochs 0 --updates 500 --save modelos\ppo_gd_scratch.pt
```

All checkpoints are saved under `modelos/` (which is ignored by `.gitignore`).

---

## 7. Integrating the Bridge Into Custom Code

### Using `GDRealEnv` with Any RL Library (e.g. Stable-Baselines3 or Custom PyTorch)
`GDRealEnv` implements the standard Gymnasium `Env` API (`Discrete(2)` actions: `0 = release`, `1 = hold`; `Box(shape=(280,), dtype=float32)` observations):

```python
from gd_env import GDRealEnv

env = GDRealEnv(host="127.0.0.1", port=5555)
obs, info = env.reset()
while True:
    action = your_policy(obs)  # 0 or 1
    obs, reward, terminated, truncated, info = env.step(action)
    if terminated or truncated:
        obs, info = env.reset()
```

Because `GDSimEnv` and `GDRealEnv` use the exact same `encode_observation()` function from `gd_bridge.py`, any policy trained on `GDSimEnv` transfers directly to `GDRealEnv`.

### Using `GDBridgeClient` Directly (Calibration / Custom Loops)
To read raw state dictionaries without the Gym wrapper (for example, to calibrate `Fisica` in `gd_modos.py` from real GD trajectories):

```python
from gd_bridge import GDBridgeClient

with GDBridgeClient("127.0.0.1", 5555) as client:
    while True:
        state = client.recv_state()
        if state["dead"] or state["won"]:
            continue  # auto_restart handles resetLevel() on the mod side
        client.send_action(hold=0, reset=False)
```

### Wire Protocol Reference (`127.0.0.1:5555`)
Each message is a single UTF-8 JSON object terminated by `\n`.

**Game → Python (each `GJBaseGameLayer::update` tick):**
```json
{
  "x": 312.5,
  "y": 45.0,
  "vy": 8.4,
  "on_ground": false,
  "upside_down": false,
  "mini": false,
  "speed": 1.0,
  "mode": "cubo",
  "dual": false,
  "prev_hold": true,
  "percent": 12.4,
  "level_length": 2520.0,
  "dead": false,
  "won": false,
  "step": 52,
  "objects": [[140.0, -15.0, 30.0, 30.0, 2, 2]]
}
```
* `mode`: `"cubo"`, `"nave"`, `"bola"`, `"ovni"`, `"onda"`, `"robot"`, `"arana"`, or `"swing"`.
* `objects`: Sorted by `dx` ascending (up to `max_objects`), each entry `[dx, dy, w, h, kind, subtype]` where `dx = obj_x - player_x`, `dy = obj_center_y - player_y`, and `kind` is:
  * `1`: Solid / Breakable (`KIND_SOLID`)
  * `2`: Hazard / AnimatedHazard (`KIND_HAZARD`)
  * `3`: Slope (`KIND_SLOPE`)
  * `4`: Orb / Ring (`KIND_ORB`)
  * `5`: Pad (`KIND_PAD`)
  * `6`: Portal / Modifier (`KIND_PORTAL`)
  * Decorative objects (`kind == 0`) are filtered out automatically.

**Python → Game (reply per non-terminal frame):**
```json
{"hold": 1, "reset": 0}
```
* `hold`: `1` presses/holds jump (`handleButton(true, 1, true)`), `0` releases (`handleButton(false, 1, true)`). The mod only calls `handleButton` on state transitions (`hold != prev_hold`).
* `reset`: `1` forces an immediate `PlayLayer::resetLevel()`.

### Calibrating `gd_modos.py` Physics from Real GD
The physics constants in `gd_modos.py` (`Fisica`) are currently integer approximations. To measure real GD `2.2091` constants:
1. Record a jump/ship/wave/orb trace using `bridge_check.py --log datos\trace.jsonl`.
2. Plot/inspect `(step, x, y, vy)` from `datos\trace.jsonl` to measure horizontal speed per speed portal, gravity/jump impulse, and hitbox sizes.
3. Update `Fisica` (or a float-calibrated subclass) and re-run `train_rl.py --env sim` for stronger Phase 2 pre-training before Phase 3 real-game RL.

---

## 8. Troubleshooting

* **`ConnectionRefusedError` in Python:** Make sure Geometry Dash is running, **GD RL Bridge** is enabled in Geode settings, and you are **inside an active level (`PlayLayer`)** (the server starts when entering a level and pauses if you exit to menus).
* **`geode build` fails with missing `GEODE_SDK`:** Verify `echo $env:GEODE_SDK` in PowerShell points to your cloned/installed Geode SDK directory and matches `"geode": "6.1.0"`+ for GD `2.2091`.
* **Game stutters when Python is not connected or pauses:** Set `sync_mode = false` in Geode mod settings when playing manually, or keep `sync_mode = true` only while `train_rl.py` / `bridge_check.py` is running.
* **Custom triggers / Dual P2 / 2.2 Platformer:** The current bridge reads `m_player1` state and `m_objects` bounding boxes; `m_player2` state in dual mode and dynamic trigger targets are not yet separately serialized in `buildStateJson`.
