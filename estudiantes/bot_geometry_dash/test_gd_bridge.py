"""Pruebas de gd_bridge y gd_env (incluye simulacion TCP del mod Geode)."""
from __future__ import annotations

import json
import socket
import threading
import unittest

from gd_bridge import GDBridgeClient, KIND_HAZARD, KIND_SOLID, OBS_DIM, encode_observation
from gd_env import GDRealEnv, GDSimEnv, extract_sim_state, generar_nivel_aleatorio
from gd_modos import Nivel, SUELO, simulador
from gd_niveles import nivel_nave


class PruebasEncoder(unittest.TestCase):
    def test_encode_observation_tiene_dimension_fija_y_campos_esperados(self):
        state = {
            "x": 120.0,
            "y": 60.0,
            "vy": 5.0,
            "on_ground": False,
            "upside_down": True,
            "mini": True,
            "speed": 9.0,
            "mode": "nave",
            "dual": False,
            "prev_hold": True,
            "objects": [
                [150.0, 30.0, 30.0, 30.0, KIND_HAZARD, 2],
                [300.0, -30.0, 60.0, 30.0, KIND_SOLID, 0],
            ],
        }
        obs = encode_observation(state)
        self.assertEqual(len(obs), OBS_DIM)
        self.assertAlmostEqual(obs[0], 60.0 / 300.0)
        self.assertAlmostEqual(obs[1], 5.0 / 20.0)
        self.assertEqual(obs[2], 0.0)  # on_ground
        self.assertEqual(obs[3], 1.0)  # upside_down
        self.assertEqual(obs[4], 1.0)  # mini
        self.assertEqual(obs[7], 1.0)  # prev_hold
        self.assertEqual(obs[8 + 1], 1.0)  # mode "nave" one-hot
        # Primer objeto es hazard (kind=2 -> slot index 1 en one-hot de 6)
        self.assertAlmostEqual(obs[16], 150.0 / 600.0)
        self.assertEqual(obs[16 + 4 + 1], 1.0)
        # Padding al final debe ser cero
        self.assertEqual(obs[-1], 0.0)


class PruebasSimEnv(unittest.TestCase):
    def test_sim_env_resuelve_nivel_nave_con_acciones_optimas(self):
        nivel = nivel_nave()
        acciones = simulador(nivel).resolver()
        self.assertIsNotNone(acciones)

        env = GDSimEnv(nivel=nivel, procedural=False)
        obs, info = env.reset()
        self.assertEqual(len(obs), OBS_DIM)
        self.assertEqual(info["x"], 0.0)

        done = False
        total_reward = 0.0
        for h in acciones:
            obs, rew, terminated, truncated, info = env.step(h)
            total_reward += rew
            self.assertEqual(len(obs), OBS_DIM)
            self.assertFalse(truncated)
            if terminated:
                done = True
                break

        self.assertTrue(done)
        self.assertTrue(info["won"])
        self.assertFalse(info["dead"])
        self.assertGreater(total_reward, 50.0)

    def test_sim_env_muere_si_no_salta_en_pico(self):
        nivel = Nivel(spikes=[(120, 30, 30, SUELO)], end_x=500)
        env = GDSimEnv(nivel=nivel, procedural=False)
        env.reset()
        terminated = False
        info = {}
        for _ in range(100):
            _, rew, terminated, _, info = env.step(0)
            if terminated:
                self.assertEqual(rew, -20.0)
                break
        self.assertTrue(terminated)
        self.assertTrue(info["dead"])

    def test_generador_procedural_produce_niveles_validos(self):
        for seed in range(5):
            n = generar_nivel_aleatorio(seed=seed, longitud=1500.0)
            sim = simulador(n)
            s = extract_sim_state(sim, 0, sim.estado_inicial, 0)
            self.assertEqual(len(encode_observation(s)), OBS_DIM)


class PruebasRealBridgeTCP(unittest.TestCase):
    def test_real_env_protocolo_tcp_muerte_reinicio_y_victoria(self):
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        server.settimeout(3.0)
        port = server.getsockname()[1]
        received_cmds: list[dict] = []
        errors: list[Exception] = []

        def fake_geode_mod() -> None:
            try:
                conn, _ = server.accept()
                with conn:
                    conn.settimeout(3.0)
                    with conn.makefile("r", encoding="utf-8") as f:
                        def send_state(x, step, attempt_id, *, dead=False, won=False, prev_hold=False):
                            msg = {
                                "debug_bridge_revision": "strict_protocol_v1",
                                "debug_sync_mode": True,
                                "debug_auto_restart": False,
                                "debug_pending_won": won,
                                "attempt_id": attempt_id,
                                "x": x,
                                "y": 0.0,
                                "vy": 0.0,
                                "on_ground": True,
                                "upside_down": False,
                                "mini": False,
                                "speed": 6.0,
                                "mode": "cubo",
                                "dual": False,
                                "prev_hold": prev_hold,
                                "percent": min(100.0, x / 10.0),
                                "level_length": 1000.0,
                                "dead": dead,
                                "won": won,
                                "step": step,
                                "objects": [[150.0, 0.0, 30.0, 30.0, KIND_HAZARD, 2]],
                            }
                            conn.sendall((json.dumps(msg) + "\n").encode("utf-8"))

                        def expect(hold, reset):
                            cmd = json.loads(f.readline())
                            received_cmds.append(cmd)
                            expected = {"hold": hold, "reset": reset}
                            if cmd != expected:
                                raise ValueError(f"Expected {expected}, got {cmd}")

                        # Initial handshake. Every reset requires an explicit command.
                        send_state(0.0, 0, 1)
                        expect(0, 1)
                        send_state(0.0, 0, 2)
                        expect(1, 0)
                        send_state(10.0, 1, 2, dead=True, prev_hold=True)
                        # Terminal state waits for reset; no automatic restart.
                        expect(0, 1)
                        send_state(0.0, 0, 3)
                        expect(0, 0)
                        send_state(1000.0, 1, 3, won=True)
            except Exception as exc:
                errors.append(exc)
            finally:
                server.close()

        th = threading.Thread(target=fake_geode_mod, daemon=True)
        th.start()
        env = GDRealEnv(host="127.0.0.1", port=port, timeout=3.0)
        try:
            obs, info = env.reset()
            self.assertEqual(len(obs), OBS_DIM)
            self.assertEqual(info["x"], 0.0)
            self.assertEqual(env.last_state_dict["attempt_id"], 2)
            self.assertEqual(env.last_state_dict["step"], 0)

            obs, rew, terminated, truncated, info = env.step(1)
            self.assertTrue(terminated)
            self.assertFalse(truncated)
            self.assertTrue(info["dead"])
            self.assertFalse(info["won"])
            self.assertEqual(rew, -20.0)
            self.assertEqual(env.last_state_dict["attempt_id"], 2)
            self.assertEqual(env.last_state_dict["step"], 1)

            obs2, info2 = env.reset()
            self.assertEqual(len(obs2), OBS_DIM)
            self.assertEqual(info2["x"], 0.0)
            self.assertEqual(env.last_state_dict["attempt_id"], 3)
            self.assertEqual(env.last_state_dict["step"], 0)

            obs2, rew2, terminated2, truncated2, info2 = env.step(0)
            self.assertTrue(terminated2)
            self.assertFalse(truncated2)
            self.assertTrue(info2["won"])
            self.assertFalse(info2["dead"])
            self.assertGreater(rew2, 50.0)
            self.assertEqual(env.last_state_dict["attempt_id"], 3)
            self.assertEqual(env.last_state_dict["step"], 1)
        finally:
            env.close()
            th.join(timeout=4.0)

        self.assertFalse(th.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(received_cmds, [
            {"hold": 0, "reset": 1}, {"hold": 1, "reset": 0},
            {"hold": 0, "reset": 1}, {"hold": 0, "reset": 0},
        ])


if __name__ == "__main__":
    unittest.main()
