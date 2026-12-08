"""CLI entrypoint: python -m dwarf_sim ..."""
import argparse
import json
import sys
from .config import make_config, load_config
from .engine import SurvivalSimulator
from .runner import evaluate,benchmark
from .compat import run_compat
from .calibration import write_summary
from .constants import VERSION
from .source_audit import write_audit
from .real_probe import save_probe, capture_named
from .measurement import compare_files


def parser_config(p):
    p.add_argument("--scenario",default=None,help="convenient, scarce_food, scarce_drinks, container_shortage, labor_shortage, dry_site, hostile_site, combined_scarcity")
    p.add_argument("--embark",choices=["convenient","forest","mountain","dry","hostile"])
    p.add_argument("--difficulty",choices=["easy","normal","hard","brutal"])
    p.add_argument("--enemies",choices=["off","low","normal","high"])
    p.add_argument("--economy",choices=["abundant","normal","scarce"])
    p.add_argument("--water",choices=["auto","abundant","limited","none"])
    p.add_argument("--duration-years","--years",type=float,dest="years")
    p.add_argument("--population",type=int)
    p.add_argument("--seed",type=int)
    p.add_argument("--decision-days",type=int)
    p.add_argument("--randomize-start",action="store_true")
    p.add_argument("--fast-train",action="store_true",help="Disable large event/daily/transition logs for repeated in-memory training")
    p.add_argument("--config",help="JSON with SimulationConfig fields; CLI overrides specified keys")
    p.add_argument("--initial-json",help="JSON object of start resources, e.g. {\"FOOD\":15,\"drinks\":20}")


def build_config(args):
    base=load_config(args.config).as_dict() if args.config else {}
    scenario=args.scenario or base.get("scenario","convenient")
    overrides={k:getattr(args,k) for k in ("embark","difficulty","enemies","economy","water","years","population","seed","decision_days") if getattr(args,k) is not None}
    if args.randomize_start:overrides["randomized_start"]=True
    if args.fast_train:overrides.update(record_events=False,record_daily=False,record_transitions=False,record_actions=False)
    if args.initial_json:
        data=json.loads(args.initial_json)
        if not isinstance(data,dict):raise ValueError("--initial-json must be a JSON object")
        overrides["initial"]={**base.get("initial",{}),**data}
    base.update(overrides)
    base["scenario"]=scenario
    return make_config(**base)


def main(argv=None):
    p=argparse.ArgumentParser(prog="python -m dwarf_sim",description="Approximate DF survival-economy simulator (stdlib-only)")
    p.add_argument("--version",action="version",version=VERSION)
    sub=p.add_subparsers(dest="cmd",required=True)
    r=sub.add_parser("run",help="Run one policy and always write report artifacts")
    parser_config(r)
    r.add_argument("--policy",default="threshold",help="wait, threshold, investor, random, or package.module:ClassName")
    r.add_argument("--policy-args",default="{}",help="JSON constructor arguments")
    r.add_argument("--out",default="results/run",help="Output directory")
    b=sub.add_parser("benchmark",help="Compare policies with paired seeds, reports per episode")
    parser_config(b)
    b.add_argument("--policies",nargs="+",default=["wait","threshold","investor"])
    b.add_argument("--seeds",nargs="+",type=int,default=[11,22,33])
    b.add_argument("--policy-args",default="{}",help="JSON constructor arguments shared by each policy")
    b.add_argument("--out",default="results/benchmark")
    pr=sub.add_parser("inspect",help="Print an initial state and scenario assumptions")
    parser_config(pr)
    cal=sub.add_parser("calibrate",help="Summarize real-game measurement CSV (does not modify game parameters)")
    cal.add_argument("--input",required=True)
    cal.add_argument("--out",default="results/calibration_summary.json")
    sim=sub.add_parser("dfhack-run",help="Allow-listed simulator subset of the existing DFHack command vocabulary")
    sim.add_argument("--state",default=None,help="Local JSON simulator session file")
    sim.add_argument("remaining",nargs=argparse.REMAINDER)
    au=sub.add_parser("source-audit",help="Inspect uploaded DFHack zip and optional PE header without executing either")
    au.add_argument("--hack-zip",required=True)
    au.add_argument("--exe",default=None)
    au.add_argument("--out",default="results/source_audit.json")
    rp=sub.add_parser("real-probe",help="Optional READ-ONLY probe of an installed, currently running DFHack game")
    rp.add_argument("--df-root",required=True)
    rp.add_argument("--out",default="results/real_probe.json")
    cap=sub.add_parser("capture",help="Capture a timestamped, named read-only fortress snapshot")
    cap.add_argument("--df-root",required=True)
    cap.add_argument("--name",required=True)
    cap.add_argument("--out-dir",default="results/measurements")
    cmp=sub.add_parser("compare-snapshots",help="Reconcile two read-only snapshots")
    cmp.add_argument("--before",required=True)
    cmp.add_argument("--after",required=True)
    cmp.add_argument("--out",required=True)
    a=p.parse_args(argv)
    try:
        if a.cmd=="source-audit":
            data=write_audit(a.hack_zip,a.out,a.exe)
            print(json.dumps({"audit":a.out,"version":data["archive_version_label"],"documented_apis":data["documented_apis"]},indent=2))
            return 0
        if a.cmd=="real-probe":
            data=save_probe(a.df_root,a.out)
            print(json.dumps({"saved":a.out,"world":data["world"],"fort":data["fort"],"citizens":data.get("citizens")},indent=2))
            return 0
        if a.cmd=="capture":
            path,data=capture_named(a.df_root,a.name,a.out_dir)
            print(json.dumps({"saved":str(path),"world":data["world"],"fort":data["fort"],
                              "paused":data["paused"],"items":len(data.get("items",[]))}))
            return 0
        if a.cmd=="compare-snapshots":
            data=compare_files(a.before,a.after,a.out)
            print(json.dumps({"saved":a.out,"elapsed_ticks":data["elapsed_ticks"],
                              "consumption":data["consumption"]["status"]}))
            return 0
        if a.cmd=="dfhack-run":return run_compat(a.remaining,state_path=a.state)
        if a.cmd=="calibrate":
            data=write_summary(a.input,a.out)
            print(json.dumps({"summary":a.out,"record_count":data["record_count"],"processes":list(data["processes"])}));return 0
        c=build_config(a)
        if a.cmd=="inspect":
            x=SurvivalSimulator(c)
            print(json.dumps({"config":c.as_dict(),"observation":x.observe(),"mechanics_status":"mixed documented/uncalibrated"},indent=2))
            return 0
        kwargs=json.loads(a.policy_args)
        if not isinstance(kwargs,dict):raise ValueError("--policy-args must be a JSON object")
        if a.cmd=="run":
            report=evaluate(c,a.policy,out=a.out,policy_kwargs=kwargs)
            print(json.dumps({"report":f"{a.out}/report.json","policy":a.policy,
                "survival_days":report["metrics"]["survival_objective_days"],
                "alive_at_end":report["metrics"]["alive_at_end"],
                "outcome":report["outcome"]["reason"]},indent=2))
            return 0
        if a.cmd=="benchmark":
            print(json.dumps(benchmark(c,a.policies,a.seeds,a.out,kwargs),indent=2));return 0
    except (ValueError,FileNotFoundError,FileExistsError,TimeoutError,RuntimeError,
            TypeError,ImportError,AttributeError) as ex:
        p.exit(2,f"error: {ex}\n")
    return 0

if __name__=="__main__":sys.exit(main())
