"""Experiment runner and file outputs. Uses only the Python standard library."""
from __future__ import annotations
import csv
import json
import math
import time
import platform
from pathlib import Path
from statistics import mean, pstdev
from .engine import SurvivalSimulator
from .policies import load_policy


def _write_csv(path, rows):
    if not rows:return
    keys=list(rows[0])
    with path.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=keys,extrasaction="ignore")
        w.writeheader();w.writerows(rows)


def _jsonl(path,records):
    with path.open("w",encoding="utf-8") as f:
        for item in records:f.write(json.dumps(item,ensure_ascii=False,separators=(",",":"))+"\n")


def export_run(sim,path,*,policy_name="unknown"):
    p=Path(path);p.mkdir(parents=True,exist_ok=True)
    report=sim.report()
    report["meta"]["policy_name"]=policy_name
    (p/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    _write_csv(p/"daily.csv",sim.daily)
    _jsonl(p/"events.jsonl",sim.events)
    _jsonl(p/"actions.jsonl",sim.action_log)
    _jsonl(p/"transitions.jsonl",sim.transitions)
    (p/"final_state.json").write_text(json.dumps(sim.observe(),indent=2)+"\n",encoding="utf-8")
    return report


def evaluate(config, policy_name="threshold",out=None, policy_kwargs=None):
    began=time.perf_counter()
    sim=SurvivalSimulator(config)
    policy=load_policy(policy_name,policy_kwargs)
    obs=sim.observe()
    if callable(getattr(policy,"reset",None)):policy.reset(obs,config.as_dict())
    cumulative_reward=0.0
    while not sim.terminated and not sim.truncated:
        action=policy.act(obs)
        next_obs,reward,terminated,truncated,info=sim.step(action)
        cumulative_reward+=reward
        if callable(getattr(policy,"observe_transition",None)):
            policy.observe_transition(obs,action,reward,next_obs,terminated,truncated,info)
        obs=next_obs
    report=export_run(sim,out,policy_name=policy_name) if out is not None else sim.report()
    report["metrics"]["cumulative_training_reward"]=cumulative_reward
    wall=max(0.000001,time.perf_counter()-began)
    report["metrics"]["wall_clock_seconds"]=round(wall,6)
    report["metrics"]["simulated_days_per_real_second"]=round(sim.day/wall,3)
    report["meta"]["python_version"]=platform.python_version()
    report["meta"]["host_platform"]=platform.system()
    if out is not None:
        (Path(out)/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    return report


def benchmark(config, policies, seeds, output, policy_kwargs=None):
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for name in policies:
        for seed in seeds:
            config_data=config.as_dict();config_data["seed"]=int(seed)
            from .config import SimulationConfig
            test_config=SimulationConfig.from_dict(config_data)
            safe="".join(ch if ch.isalnum() or ch in ("-","_") else "_" for ch in name)
            path=out/f"{safe}_seed{seed}"
            report=evaluate(test_config,name,out=path,policy_kwargs=policy_kwargs)
            m=report["metrics"]
            rows.append({"policy":name,"seed":seed,"scenario":config.scenario,
                         "survival_days":m["survival_objective_days"],
                         "dwarf_days":m["dwarf_days_alive"],
                         "alive_end":m["alive_at_end"],
                         "food_unmet":m["food_unmet_dwarf_days"],
                         "hydration_unmet":m["hydration_unmet_dwarf_days"],
                         "first_death_cause":report["outcome"]["first_death_cause"],
                         "actions_rejected":m["actions_rejected"],
                         "investments_completed":sum(m["investments_completed"].values())})
    _write_csv(out/"comparison.csv",rows)
    summaries=[]
    for name in policies:
        vals=[r["survival_days"] for r in rows if r["policy"]==name]
        summaries.append({"policy":name,"episodes":len(vals),"survival_days_mean":mean(vals),
                          "survival_days_std":pstdev(vals) if len(vals)>1 else 0,
                          "min":min(vals),"max":max(vals)})
    result={"comparison":summaries,"runs":len(rows),"paired_seeds":list(seeds),
            "noted_limitation":"Simulator-only outcomes; not evidence of real-game survival."}
    (out/"comparison.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    return result
