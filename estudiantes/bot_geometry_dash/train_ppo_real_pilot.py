"""Small live PPO pilot, for local offline Geometry Dash levels only.
Uses the updated repository GDRealEnv and train_ppo; does not edit them.
"""
import argparse
import csv
import math
import random
from pathlib import Path

import numpy as np
import torch
from gd_env import GDRealEnv
from train_rl import ActorCritic, train_ppo


class LoggedEnv:
    def __init__(self, env, file, level, expected_length=None):
        self.env = env
        self.file = file
        self.level = level
        self.expected_length = expected_length
        self.writer = csv.DictWriter(file, fieldnames=[
            "level", "episode", "attempt_id", "steps", "total_steps",
            "outcome", "percent", "x", "return", "hold_count", "win_rate_last20"])
        self.writer.writeheader()
        self.file.flush()
        self.episode = 0
        self.total_steps = 0
        self.recent = []

    def reset(self, **kwargs):
        obs, info = self.env.reset(**kwargs)
        s = self.env.last_state_dict
        length = float(s.get("level_length", 0))
        if self.expected_length is not None and abs(length-self.expected_length)>5:
            raise RuntimeError(f"Wrong level or length: expected {self.expected_length}, got {length}")
        self.steps = 0
        self.ret = 0.0
        self.holds = 0
        self.episode += 1
        return obs, info

    def step(self, action):
        obs, reward, terminated, truncated, info = self.env.step(action)
        self.steps += 1
        self.total_steps += 1
        self.ret += reward
        self.holds += int(bool(action))
        if terminated or truncated:
            outcome = "WIN" if info.get("won") else "DEAD" if info.get("dead") else "LIMIT"
            self.recent.append(outcome == "WIN")
            rate = sum(self.recent[-20:])/len(self.recent[-20:])
            self.writer.writerow({"level": self.level, "episode": self.episode,
                "attempt_id": self.env.last_state_dict.get("attempt_id"),
                "steps": self.steps, "total_steps": self.total_steps,
                "outcome": outcome, "percent": info.get("percent"),
                "x": info.get("x"), "return": self.ret, "hold_count": self.holds,
                "win_rate_last20": rate})
            self.file.flush()
            print(f"EP {self.episode}: {outcome} pct={float(info.get('percent',0)):.2f} "
                  f"steps={self.steps} win_rate_last20={rate:.1%}", flush=True)
        return obs, reward, terminated, truncated, info

    def close(self):
        self.env.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--load", type=Path, required=True)
    p.add_argument("--save", type=Path, required=True)
    p.add_argument("--episodes-log", type=Path, required=True)
    p.add_argument("--level", required=True)
    p.add_argument("--expected-length", type=float)
    p.add_argument("--updates", type=int, default=20)
    p.add_argument("--rollout-steps", type=int, default=2048)
    p.add_argument("--lr", type=float, default=3e-5)
    p.add_argument("--gamma", type=float, default=.999)
    p.add_argument("--gae-lambda", type=float, default=.99)
    p.add_argument("--threads", type=int, default=2)
    p.add_argument("--seed", type=int, default=123)
    p.add_argument("--port", type=int, default=5555)
    args = p.parse_args()
    if not args.load.is_file(): p.error("Input checkpoint not found")
    if len({args.load.resolve(),args.save.resolve(),args.episodes_log.resolve()}) != 3:
        p.error("Use distinct input/output paths")
    if args.save.exists() or args.episodes_log.exists():
        p.error("Output already exists; choose new names")
    if min(args.updates,args.rollout_steps,args.threads)<1 or not math.isfinite(args.lr) or args.lr<=0:
        p.error("Invalid training sizes or learning rate")
    if not (0<args.gamma<=1 and 0<=args.gae_lambda<=1):
        p.error("Invalid discount or GAE lambda")
    if args.expected_length is not None and (not math.isfinite(args.expected_length) or args.expected_length<=0):
        p.error("Invalid expected length")
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.set_num_threads(args.threads)
    model = ActorCritic()
    model.load_state_dict(torch.load(args.load,map_location="cpu",weights_only=True))
    args.save.parent.mkdir(parents=True,exist_ok=True)
    args.episodes_log.parent.mkdir(parents=True,exist_ok=True)
    print(f"Loaded {args.load}; level={args.level}; updates={args.updates}; "
          f"rollout={args.rollout_steps}; lr={args.lr}; gamma={args.gamma}; "
          f"lambda={args.gae_lambda}; seed={args.seed}",flush=True)
    with args.episodes_log.open("x",newline="",encoding="utf-8") as f:
        env = LoggedEnv(GDRealEnv(port=args.port, timeout=10), f, args.level, args.expected_length)
        try:
            train_ppo(env=env,model=model,device=torch.device("cpu"),
                      updates=args.updates,rollout_steps=args.rollout_steps,
                      gamma=args.gamma,gae_lambda=args.gae_lambda,lr=args.lr,
                      save_path=args.save)
        finally:
            env.close()
    print(f"Checkpoint: {args.save}; episodes: {args.episodes_log}",flush=True)


if __name__ == "__main__":
    main()
