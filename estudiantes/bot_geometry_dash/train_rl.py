"""train_rl.py - Behavioral Cloning warmstart + PPO training for Geometry Dash.

Supports both the fast Python simulator (GDSimEnv) and the live Geode bridge (GDRealEnv):
    python train_rl.py --env sim --bc-epochs 10 --updates 50 --save modelos/ppo_gd.pt
    python train_rl.py --env real --load modelos/ppo_gd.pt --updates 200 --save modelos/ppo_gd_real.pt
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

try:
    import numpy as np
    import torch
    import torch.nn as nn
    from torch.distributions import Categorical
except ImportError as exc:  # pragma: no cover - ML deps are installed on training machine
    raise SystemExit(
        "Missing ML dependencies (torch, numpy). Install them with:\n"
        "  pip install -r requirements.txt"
    ) from exc

from gd_bridge import OBS_DIM, encode_observation
from gd_env import GDRealEnv, GDSimEnv, extract_sim_state, generar_nivel_aleatorio
from gd_modos import simulador
from gd_niveles import TODOS


class ActorCritic(nn.Module):
    """Lightweight MLP Actor-Critic operating on the shared 280-dim state+lookahead vector."""

    def __init__(self, obs_dim: int = OBS_DIM, hidden: int = 256):
        super().__init__()
        self.backbone = nn.Sequential(
            nn.Linear(obs_dim, hidden),
            nn.Tanh(),
            nn.Linear(hidden, hidden),
            nn.Tanh(),
        )
        self.actor = nn.Linear(hidden, 2)
        self.critic = nn.Linear(hidden, 1)

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        h = self.backbone(x)
        return self.actor(h), self.critic(h).squeeze(-1)

    def act(self, obs: np.ndarray, deterministic: bool = False) -> tuple[int, float, float]:
        with torch.no_grad():
            x = torch.as_tensor(obs, dtype=torch.float32).unsqueeze(0)
            logits, value = self.forward(x)
            dist = Categorical(logits=logits)
            action = torch.argmax(logits, dim=-1) if deterministic else dist.sample()
            log_prob = dist.log_prob(action)
            return int(action.item()), float(log_prob.item()), float(value.item())


def collect_bc_dataset(extra_random: int = 20) -> tuple[np.ndarray, np.ndarray]:
    """Generate expert (obs, hold) pairs using SimuladorModos.resolver() on solvable levels."""
    obs_list: list[list[float]] = []
    act_list: list[int] = []

    niveles = [fab() for fab in TODOS.values()]
    for i in range(extra_random):
        niveles.append(generar_nivel_aleatorio(seed=1000 + i, longitud=1800.0))

    for nivel in niveles:
        sim = simulador(nivel)
        inputs = sim.resolver()
        if inputs is None:
            continue
        s = sim.estado_inicial
        prev = 0
        for t, h in enumerate(inputs):
            state_dict = extract_sim_state(sim, t, s, prev)
            obs_list.append(encode_observation(state_dict))
            act_list.append(int(h))
            s = sim.paso(t, s, h)
            if s is None:
                break
            prev = int(h)

    return np.asarray(obs_list, dtype=np.float32), np.asarray(act_list, dtype=np.int64)


def run_bc_warmstart(
    model: ActorCritic,
    device: torch.device,
    epochs: int = 15,
    lr: float = 1e-3,
    batch_size: int = 128,
) -> None:
    obs_np, act_np = collect_bc_dataset()
    if len(obs_np) == 0:
        print("Warning: no expert demonstrations collected for BC.")
        return

    print(f"BC warmstart: {len(obs_np)} expert frames collected.")
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    loss_fn = nn.CrossEntropyLoss()
    n = len(obs_np)

    for epoch in range(1, epochs + 1):
        perm = np.random.permutation(n)
        total_loss = 0.0
        correct = 0
        for start in range(0, n, batch_size):
            idx = perm[start : start + batch_size]
            bx = torch.as_tensor(obs_np[idx], device=device)
            by = torch.as_tensor(act_np[idx], device=device)
            logits, _ = model(bx)
            loss = loss_fn(logits, by)
            opt.zero_grad()
            loss.backward()
            opt.step()
            total_loss += float(loss.item()) * len(idx)
            correct += int((logits.argmax(dim=-1) == by).sum().item())
        if epoch == 1 or epoch % 5 == 0 or epoch == epochs:
            print(f"  BC epoch {epoch:2d}/{epochs}: loss={total_loss / n:.4f}, acc={correct / n:.3f}")


def train_ppo(
    env: Any,
    model: ActorCritic,
    device: torch.device,
    updates: int = 100,
    rollout_steps: int = 1024,
    gamma: float = 0.99,
    gae_lambda: float = 0.95,
    clip_eps: float = 0.2,
    lr: float = 3e-4,
    ppo_epochs: int = 4,
    minibatch_size: int = 128,
    save_path: Path | None = None,
) -> None:
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    obs, _ = env.reset()
    ep_ret = 0.0
    best_pct = 0.0
    ep_pcts: list[float] = []

    for upd in range(1, updates + 1):
        buf_obs: list[np.ndarray] = []
        buf_act: list[int] = []
        buf_logp: list[float] = []
        buf_rew: list[float] = []
        buf_done: list[float] = []
        buf_val: list[float] = []

        for _ in range(rollout_steps):
            obs_arr = np.asarray(obs, dtype=np.float32)
            with torch.no_grad():
                xt = torch.as_tensor(obs_arr, device=device).unsqueeze(0)
                logits, val = model(xt)
                dist = Categorical(logits=logits)
                act_t = dist.sample()
                logp_t = dist.log_prob(act_t)

            act = int(act_t.item())
            next_obs, rew, terminated, truncated, info = env.step(act)
            done = bool(terminated or truncated)

            buf_obs.append(obs_arr)
            buf_act.append(act)
            buf_logp.append(float(logp_t.item()))
            buf_rew.append(float(rew))
            buf_done.append(1.0 if done else 0.0)
            buf_val.append(float(val.item()))

            ep_ret += float(rew)
            best_pct = max(best_pct, float(info.get("percent", 0.0)))

            if done:
                ep_pcts.append(float(info.get("percent", 0.0)))
                obs, _ = env.reset()
                ep_ret = 0.0
            else:
                obs = next_obs

        with torch.no_grad():
            xt = torch.as_tensor(np.asarray(obs, dtype=np.float32), device=device).unsqueeze(0)
            _, next_val_t = model(xt)
            next_val = float(next_val_t.item())

        adv = np.zeros(rollout_steps, dtype=np.float32)
        last_gae = 0.0
        for t in reversed(range(rollout_steps)):
            nv = next_val if t == rollout_steps - 1 else buf_val[t + 1]
            non_term = 1.0 - buf_done[t]
            delta = buf_rew[t] + gamma * nv * non_term - buf_val[t]
            last_gae = delta + gamma * gae_lambda * non_term * last_gae
            adv[t] = last_gae
        ret = adv + np.asarray(buf_val, dtype=np.float32)
        adv = (adv - adv.mean()) / (adv.std() + 1e-8)

        t_obs = torch.as_tensor(np.asarray(buf_obs, dtype=np.float32), device=device)
        t_act = torch.as_tensor(np.asarray(buf_act, dtype=np.int64), device=device)
        t_old_logp = torch.as_tensor(np.asarray(buf_logp, dtype=np.float32), device=device)
        t_adv = torch.as_tensor(adv, device=device)
        t_ret = torch.as_tensor(ret, device=device)

        for _ in range(ppo_epochs):
            perm = torch.randperm(rollout_steps, device=device)
            for start in range(0, rollout_steps, minibatch_size):
                idx = perm[start : start + minibatch_size]
                logits, values = model(t_obs[idx])
                dist = Categorical(logits=logits)
                new_logp = dist.log_prob(t_act[idx])
                entropy = dist.entropy().mean()

                ratio = torch.exp(new_logp - t_old_logp[idx])
                surr1 = ratio * t_adv[idx]
                surr2 = torch.clamp(ratio, 1.0 - clip_eps, 1.0 + clip_eps) * t_adv[idx]
                policy_loss = -torch.min(surr1, surr2).mean()
                value_loss = 0.5 * ((values - t_ret[idx]) ** 2).mean()
                loss = policy_loss + 0.5 * value_loss - 0.01 * entropy

                opt.zero_grad()
                loss.backward()
                nn.utils.clip_grad_norm_(model.parameters(), 0.5)
                opt.step()

        avg_pct = float(np.mean(ep_pcts[-20:])) if ep_pcts else 0.0
        print(
            f"Update {upd:4d}/{updates} | episodes={len(ep_pcts):4d} | "
            f"avg_pct(20)={avg_pct:5.1f}% | best_pct={best_pct:5.1f}%"
        )

        if save_path is not None and (upd % 10 == 0 or upd == updates):
            save_path.parent.mkdir(parents=True, exist_ok=True)
            torch.save(model.state_dict(), save_path)


def main() -> None:
    ap = argparse.ArgumentParser(description="Train GD RL agent in sim or via real Geode bridge.")
    ap.add_argument("--env", choices=("sim", "real"), default="sim")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5555)
    ap.add_argument("--bc-epochs", type=int, default=10)
    ap.add_argument("--updates", type=int, default=50)
    ap.add_argument("--rollout-steps", type=int, default=1024)
    ap.add_argument("--load", type=Path, default=None)
    ap.add_argument("--save", type=Path, default=Path("modelos/ppo_gd.pt"))
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    args = ap.parse_args()

    device = torch.device(args.device)
    model = ActorCritic().to(device)
    if args.load is not None and not args.load.is_file():
        ap.error(f"Checkpoint does not exist: {args.load}")
    if args.load is not None:
        model.load_state_dict(torch.load(args.load, map_location=device, weights_only=True))
        print(f"Loaded checkpoint from {args.load}")

    if args.bc_epochs > 0:
        run_bc_warmstart(model, device=device, epochs=args.bc_epochs)

    env: Any = (
        GDRealEnv(host=args.host, port=args.port)
        if args.env == "real"
        else GDSimEnv(procedural=True)
    )
    try:
        train_ppo(
            env=env,
            model=model,
            device=device,
            updates=args.updates,
            rollout_steps=args.rollout_steps,
            save_path=args.save,
        )
    finally:
        if hasattr(env, "close"):
            env.close()


if __name__ == "__main__":
    main()
