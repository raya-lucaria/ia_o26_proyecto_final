"""Evaluador común con episodios atómicos, reanudación y auditoría.

Ejecutar desde ``estudiantes/dwarf_fortress`` con::

    python -m evaluacion_comparativa.runner preflight --artifact-root RUTA
    python -m evaluacion_comparativa.runner run --artifact-root RUTA --output-root RUTA ...

Los artefactos y resultados deben permanecer fuera del repositorio.
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time
import traceback
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = PROJECT_ROOT.parents[1]
SIMULATOR_ROOT = PROJECT_ROOT / "simulator"
for entry in (PROJECT_ROOT, SIMULATOR_ROOT):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from dwarf_sim import SurvivalSimulator, make_config  # noqa: E402
from dwarf_sim.constants import DAYS_PER_YEAR  # noqa: E402
from dwarf_sim.portable import PortableSimulator  # noqa: E402

from .registry import GROUPS, RESERVED_FINAL_SEEDS, STRATEGIES, StrategySpec  # noqa: E402


SCHEMA_VERSION = 1
DEFAULT_STRATEGIES = tuple(STRATEGIES)
EVALUATOR_FILES = (
    "estudiantes/dwarf_fortress/evaluacion_comparativa/registry.py",
    "estudiantes/dwarf_fortress/evaluacion_comparativa/runner.py",
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + f".{os.getpid()}.tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def atomic_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + f".{os.getpid()}.tmp")
    fields = sorted({key for row in rows for key in row})
    with temporary.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        if fields:
            writer.writeheader()
            writer.writerows(rows)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def git_output(*arguments: str) -> str:
    result = subprocess.run(
        ["git", *arguments], cwd=REPOSITORY_ROOT, text=True,
        capture_output=True, check=True,
    )
    return result.stdout.strip()


def ensure_outside_repository(path: Path, label: str) -> Path:
    resolved = path.expanduser().resolve()
    try:
        resolved.relative_to(REPOSITORY_ROOT.resolve())
    except ValueError:
        return resolved
    raise ValueError(f"{label} debe estar fuera del repositorio: {resolved}")


def validate_seeds(seeds: list[int]) -> None:
    repeated = sorted(set(seeds) & RESERVED_FINAL_SEEDS)
    if repeated:
        raise ValueError(
            "Semillas finales/reservadas prohibidas: " + ", ".join(map(str, repeated))
        )


def source_status(spec: StrategySpec) -> list[dict]:
    rows = []
    for source in spec.source_files:
        path = REPOSITORY_ROOT / source.path
        expected_blob = None
        actual_blob = None
        error = None
        try:
            expected_blob = git_output("rev-parse", f"{source.commit}:{source.path}")
            if path.exists():
                actual_blob = git_output("hash-object", str(path))
            else:
                error = "archivo local ausente"
        except (OSError, subprocess.CalledProcessError) as exc:
            error = str(exc)
        rows.append({
            "path": source.path,
            "source_commit": source.commit,
            "expected_git_blob": expected_blob,
            "actual_git_blob": actual_blob,
            "matches": bool(expected_blob and actual_blob == expected_blob),
            "error": error,
        })
    return rows


def module_version(module_name: str) -> tuple[str | None, str | None]:
    try:
        module = importlib.import_module(module_name)
        version = getattr(module, "__version__", None)
        if version is None:
            from importlib.metadata import version as distribution_version
            version = distribution_version(module_name)
        return str(version), None
    except Exception as exc:  # preflight must report, not conceal, import failures
        return None, f"{type(exc).__name__}: {exc}"


def strategy_preflight(spec: StrategySpec, artifact_root: Path) -> dict:
    sources = source_status(spec)
    dependencies = []
    dependency_ok = True
    warnings = []
    for dependency in spec.dependencies:
        version, error = module_version(dependency.module)
        matches = error is None and (
            dependency.expected_version_prefix is None
            or bool(version and version.startswith(dependency.expected_version_prefix))
        )
        dependency_ok &= error is None
        if error is None and not matches:
            warnings.append(
                f"{dependency.module}={version}; versión original esperada "
                f"{dependency.expected_version_prefix}*"
            )
        dependencies.append({
            "module": dependency.module,
            "expected_version_prefix": dependency.expected_version_prefix,
            "actual_version": version,
            "matches": matches,
            "error": error,
        })

    artifacts = []
    artifact_ok = True
    for artifact in spec.artifacts:
        path = artifact_root / artifact.relative_path
        exists = path.is_file()
        actual = sha256_file(path) if exists else None
        matches = exists and actual.lower() == artifact.sha256.lower()
        artifact_ok &= matches
        artifacts.append({
            "key": artifact.key,
            "path": str(path),
            "required_sha256": artifact.sha256,
            "actual_sha256": actual,
            "exists": exists,
            "matches": matches,
        })

    import_error = None
    try:
        importlib.import_module(spec.implementation.split(":", 1)[0])
    except Exception as exc:
        import_error = f"{type(exc).__name__}: {exc}"

    source_ok = all(row["matches"] for row in sources)
    blockers = []
    if not source_ok:
        blockers.append("los archivos locales no coinciden con sus commits fuente")
    if not dependency_ok:
        blockers.append("dependencia ausente")
    if not artifact_ok:
        blockers.append("artefacto ausente o con SHA-256 incorrecto")
    if import_error:
        blockers.append("falló la importación")
    return {
        "name": spec.name,
        "group": spec.group,
        "runnable": not blockers,
        "blockers": blockers,
        "warnings": warnings,
        "implementation": spec.implementation,
        "source_ref": spec.source_ref,
        "source_commit": spec.source_commit,
        "sources": sources,
        "dependencies": dependencies,
        "artifacts": artifacts,
        "import_error": import_error,
        "observation_contract": spec.observation_contract,
        "action_contract": spec.action_contract,
        "native_decision_days": spec.native_decision_days,
        "original_conditions": spec.original_conditions,
        "oracle": spec.oracle,
    }


def run_preflight(names: list[str], artifact_root: Path) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "checked_utc": utc_now(),
        "python": {"version": platform.python_version(), "executable": sys.executable},
        "artifact_root": str(artifact_root),
        "strategies": {
            name: strategy_preflight(STRATEGIES[name], artifact_root) for name in names
        },
    }


def artifact_path(job: dict, key: str) -> Path:
    rows = job["preflight"]["artifacts"]
    for row in rows:
        if row["key"] == key:
            return Path(row["path"])
    raise KeyError(f"Artefacto no declarado: {key}")


def build_policy(job: dict, environment):
    name = job["strategy"]
    policy_seed = int(job["policy_seed"])
    if name == "wait":
        from dwarf_sim.policies import WaitPolicy
        return WaitPolicy()
    if name == "portable_threshold":
        from dwarf_sim.portable import PortableThresholdPolicy
        return PortableThresholdPolicy()
    if name == "adaptive_score_v1":
        from strategies.heuristic.policy import AdaptiveScorePolicy
        parameters = json.loads(
            (PROJECT_ROOT / "strategies/heuristic/selected_parameters_v1.json")
            .read_text(encoding="utf-8")
        )
        return AdaptiveScorePolicy(parameters)
    if name == "neural_v3_controlled":
        from strategies.neural_network.policy import OrderControlledNeuralNetworkPolicy
        return OrderControlledNeuralNetworkPolicy(
            model_path=artifact_path(job, "nn_v3_model"),
            normalization_path=artifact_path(job, "nn_v3_normalization"),
        )
    if name == "agente_c":
        from rl.agente_c import AgenteC
        return AgenteC()
    if name == "agente_ga":
        from ga.agente_ga import AgenteGA
        return AgenteGA()
    if name == "pure_mcts":
        from strategies.mcts.policy import PureMCTSPolicy
        return PureMCTSPolicy(
            environment.sim, simulations=int(job["search_simulations"]),
            depth=int(job["search_depth"]), seed=policy_seed,
        )
    if name == "policy_value":
        from strategies.policy_value.policy import PolicyValuePolicy
        return PolicyValuePolicy(artifact_path(job, "policy_value_model"))
    if name == "neural_guided_mcts":
        from strategies.neural_mcts.policy import NeuralGuidedMCTSPolicy
        return NeuralGuidedMCTSPolicy(
            artifact_path(job, "policy_value_model"), environment.sim,
            simulations=int(job["search_simulations"]),
            depth=int(job["search_depth"]), seed=policy_seed,
        )
    raise KeyError(name)


def _jsonable(value: Any) -> Any:
    if is_dataclass(value):
        return asdict(value)
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return repr(value)


def parameter_fingerprint(policy) -> str:
    """Hash only frozen parameters, not legitimate episode memory/counters."""
    payload: dict[str, Any] = {"class": f"{type(policy).__module__}.{type(policy).__name__}"}
    if hasattr(policy, "parameters"):
        payload["parameters"] = _jsonable(policy.parameters)
    if hasattr(policy, "g"):
        payload["genome"] = _jsonable(policy.g)
    for name in (
        "simulations", "depth", "seed", "exploration", "max_pending_per_kind",
        "max_pending_total", "estimate_ttl_decisions",
    ):
        if hasattr(policy, name):
            payload[name] = _jsonable(getattr(policy, name))
    model = getattr(policy, "model", None)
    if model is None and hasattr(policy, "student"):
        model = getattr(policy.student, "model", None)
    if model is not None and hasattr(model, "state_dict"):
        digest = hashlib.sha256()
        for name, tensor in sorted(model.state_dict().items()):
            array = tensor.detach().cpu().contiguous().numpy()
            digest.update(name.encode("utf-8"))
            digest.update(str(array.dtype).encode("ascii"))
            digest.update(str(tuple(array.shape)).encode("ascii"))
            digest.update(array.tobytes())
        payload["model_state_sha256"] = digest.hexdigest()
    return sha256_bytes(canonical_json(payload).encode("utf-8"))


def current_rss() -> int | None:
    try:
        import psutil
        return int(psutil.Process().memory_info().rss)
    except Exception:
        return None


def flatten_pending(report: dict) -> tuple[dict, int]:
    production = report.get("final_state", {}).get("production", {})
    queued = production.get("queued", {}) or {}
    running = production.get("running", {}) or {}
    kinds = sorted(set(queued) | set(running))
    pending = {kind: int(queued.get(kind, 0)) + int(running.get(kind, 0)) for kind in kinds}
    return pending, sum(pending.values())


def execute_episode(job: dict) -> dict:
    spec = STRATEGIES[job["strategy"]]
    config = make_config(
        job["scenario"],
        years=float(job["horizon_days"]) / DAYS_PER_YEAR,
        seed=int(job["environment_seed"]),
        decision_days=int(job["decision_days"]),
        difficulty=job["difficulty"],
        enemies=job["enemies"],
        randomized_start=bool(job["randomized_start"]),
        record_events=False,
        record_daily=False,
        record_transitions=False,
        record_actions=True,
    )
    if spec.group == "extended":
        environment = SurvivalSimulator(config)
        observation, _ = environment.reset(seed=int(job["environment_seed"]))
        simulator = environment
    else:
        environment = PortableSimulator(config)
        observation, _ = environment.reset(seed=int(job["environment_seed"]))
        simulator = environment.sim

    policy = build_policy(job, environment)
    reset = getattr(policy, "reset", None)
    if callable(reset):
        reset(observation, config)
    before = parameter_fingerprint(policy)
    began_wall = time.perf_counter()
    began_cpu = time.process_time()
    peak_rss = current_rss()
    decisions = 0
    terminated = truncated = False
    while not (terminated or truncated):
        if time.perf_counter() - began_wall > float(job["cooperative_episode_seconds"]):
            raise TimeoutError("límite cooperativo del episodio excedido")
        if decisions >= int(job["max_decisions"]):
            raise RuntimeError("límite de decisiones excedido")
        rss = current_rss()
        if rss is not None:
            peak_rss = max(peak_rss or 0, rss)
            if rss > int(job["max_memory_mb"]) * 1024 * 1024:
                raise MemoryError("límite RSS excedido")
        action = policy.act(observation)
        next_observation, reward, terminated, truncated, info = environment.step(action)
        callback = getattr(policy, "observe_transition", None)
        if callable(callback):
            callback(
                observation, action, reward, next_observation,
                terminated, truncated, info,
            )
        observation = next_observation
        decisions += 1

    wall_seconds = time.perf_counter() - began_wall
    cpu_seconds = time.process_time() - began_cpu
    after = parameter_fingerprint(policy)
    if before != after:
        raise RuntimeError("la huella de parámetros cambió durante evaluación")
    report = simulator.report()
    metrics = report["metrics"]
    pending, pending_total = flatten_pending(report)
    jobs_completed = metrics.get("jobs_completed", {}) or {}
    return {
        "schema_version": SCHEMA_VERSION,
        "status": "complete",
        "run_id": job["run_id"],
        "manifest_id": job["manifest_id"],
        "job_id": job["job_id"],
        "strategy": spec.name,
        "group": spec.group,
        "oracle": spec.oracle,
        "scenario": job["scenario"],
        "environment_seed": int(job["environment_seed"]),
        "policy_seed": int(job["policy_seed"]),
        "horizon_days": int(job["horizon_days"]),
        "decision_days": int(job["decision_days"]),
        "native_decision_days": spec.native_decision_days,
        "frequency_override": int(job["decision_days"]) != spec.native_decision_days,
        "difficulty": job["difficulty"],
        "enemies": job["enemies"],
        "randomized_start": bool(job["randomized_start"]),
        "restricted_survival_days": metrics["survival_objective_days"],
        "censored": bool(metrics.get("all_original_alive_at_horizon", truncated)),
        "first_death_day": report.get("outcome", {}).get("first_death_day"),
        "first_death_cause": report.get("outcome", {}).get("first_death_cause"),
        "dwarf_days_alive": metrics.get("dwarf_days_alive"),
        "alive_at_end": metrics.get("alive_at_end"),
        "food_unmet_dwarf_days": metrics.get("food_unmet_dwarf_days", 0),
        "hydration_unmet_dwarf_days": metrics.get("hydration_unmet_dwarf_days", 0),
        "drinks_produced": metrics.get("drinks_produced", 0),
        "jobs_completed": jobs_completed,
        "actions_rejected": metrics.get("actions_rejected", 0),
        "pending_orders": pending,
        "pending_orders_total": pending_total,
        "decisions": decisions,
        "search_transitions": int(getattr(policy, "search_transitions", 0)),
        "search_seconds": float(getattr(policy, "search_seconds", 0.0)),
        "wall_seconds": wall_seconds,
        "cpu_seconds": cpu_seconds,
        "peak_rss_bytes": peak_rss,
        "parameter_fingerprint_before": before,
        "parameter_fingerprint_after": after,
        "parameters_unchanged": True,
        "completed_utc": utc_now(),
    }


def child_episode(job_file: Path) -> int:
    job = json.loads(job_file.read_text(encoding="utf-8"))
    result_path = Path(job["result_path"])
    try:
        result = execute_episode(job)
        atomic_json(result_path, result)
        return 0
    except BaseException as exc:
        atomic_json(result_path, {
            "schema_version": SCHEMA_VERSION,
            "status": "error",
            "run_id": job.get("run_id"),
            "manifest_id": job.get("manifest_id"),
            "job_id": job.get("job_id"),
            "strategy": job.get("strategy"),
            "group": STRATEGIES[job["strategy"]].group,
            "scenario": job.get("scenario"),
            "environment_seed": job.get("environment_seed"),
            "policy_seed": job.get("policy_seed"),
            "error_type": type(exc).__name__,
            "error": str(exc),
            "traceback": traceback.format_exc(),
            "completed_utc": utc_now(),
        })
        return 1


def evaluator_fingerprint() -> str:
    digest = hashlib.sha256()
    for relative in EVALUATOR_FILES:
        path = REPOSITORY_ROOT / relative
        digest.update(relative.encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def experiment_config(args, names: list[str], artifact_root: Path) -> dict:
    return {
        "comparison_mode": args.comparison_mode,
        "strategies": names,
        "scenarios": list(args.scenarios),
        "environment_seeds": list(args.seeds),
        "policy_seeds": list(args.policy_seeds),
        "horizon_days": args.horizon_days,
        "decision_days_override": args.decision_days,
        "difficulty": args.difficulty,
        "enemies": args.enemies,
        "randomized_start": args.randomized_start,
        "search_simulations": args.search_simulations,
        "search_depth": args.search_depth,
        "artifact_root": str(artifact_root),
        "reserved_final_seeds_used": False,
        "new_final_seed_set_selected": False,
    }


def create_or_load_manifest(
    run_dir: Path, args, names: list[str], artifact_root: Path, preflight: dict,
) -> dict:
    path = run_dir / "manifest.json"
    config = experiment_config(args, names, artifact_root)
    manifest_id = sha256_bytes(canonical_json(config).encode("utf-8"))
    if path.exists():
        if not args.resume:
            raise FileExistsError(f"El experimento existe; use --resume: {path}")
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if manifest.get("manifest_id") != manifest_id or manifest.get("experiment") != config:
            raise ValueError("La configuración no coincide con el manifiesto de reanudación")
        if manifest.get("evaluator_source_sha256") != evaluator_fingerprint():
            raise ValueError("El código del evaluador cambió desde el manifiesto")
        if manifest.get("strategy_preflight") != preflight["strategies"]:
            raise ValueError(
                "Fuentes, dependencias o artefactos cambiaron desde el manifiesto"
            )
        return manifest
    if args.resume:
        raise FileNotFoundError(f"No existe manifiesto para reanudar: {path}")
    status = git_output("status", "--short")
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "run_id": args.run_id,
        "manifest_id": manifest_id,
        "created_utc": utc_now(),
        "repository": {
            "root": str(REPOSITORY_ROOT),
            "branch": git_output("branch", "--show-current"),
            "head": git_output("rev-parse", "HEAD"),
            "working_tree_clean": not bool(status),
            "working_tree_status": status.splitlines(),
        },
        "simulator": {
            "mechanics_commit": "d0894fcf415e8f6d37a0ede0edf63e8afe88b64c",
            "portable_interface_commit": "a4aa7f5e821ea51bb59ce3757c8fa5faac2bef0a",
        },
        "evaluator_source_sha256": evaluator_fingerprint(),
        "host": {
            "python": platform.python_version(),
            "executable": sys.executable,
            "platform": platform.platform(),
            "logical_cpus": os.cpu_count(),
            "psutil": module_version("psutil")[0],
        },
        "experiment": config,
        "strategy_preflight": preflight["strategies"],
        "groups": {
            group: [name for name in names if STRATEGIES[name].group == group]
            for group in GROUPS
        },
        "notes": [
            "Comparación de sistemas congelados salvo que comparison_mode indique lo contrario.",
            "Las políticas oráculo clonan el estado interno del simulador.",
            "No se seleccionaron semillas para un nuevo benchmark final.",
        ],
    }
    atomic_json(path, manifest)
    return manifest


def job_identity(job: dict) -> dict:
    return {key: job[key] for key in (
        "run_id", "manifest_id", "strategy", "scenario", "environment_seed",
        "policy_seed", "horizon_days", "decision_days", "difficulty", "enemies",
        "randomized_start", "search_simulations", "search_depth",
    )}


def make_job(args, manifest: dict, name: str, scenario: str, env_seed: int,
             policy_seed: int) -> dict:
    spec = STRATEGIES[name]
    decision_days = args.decision_days or spec.native_decision_days
    base = {
        "run_id": args.run_id,
        "manifest_id": manifest["manifest_id"],
        "strategy": name,
        "scenario": scenario,
        "environment_seed": int(env_seed),
        "policy_seed": int(policy_seed),
        "horizon_days": int(args.horizon_days),
        "decision_days": int(decision_days),
        "difficulty": args.difficulty,
        "enemies": args.enemies,
        "randomized_start": bool(args.randomized_start),
        "search_simulations": int(args.search_simulations),
        "search_depth": int(args.search_depth),
    }
    base["job_id"] = sha256_bytes(canonical_json(base).encode("utf-8"))[:24]
    base.update({
        "preflight": manifest["strategy_preflight"][name],
        "cooperative_episode_seconds": float(args.max_episode_seconds) * 0.95,
        "max_memory_mb": int(args.max_memory_mb),
        "max_decisions": int(args.max_decisions),
    })
    return base


def validate_existing_result(path: Path, job: dict) -> dict:
    result = json.loads(path.read_text(encoding="utf-8"))
    for key, expected in job_identity(job).items():
        if result.get(key) != expected and key in result:
            raise ValueError(f"Resultado existente no coincide en {key}: {path}")
    if result.get("job_id") != job["job_id"]:
        raise ValueError(f"job_id incompatible: {path}")
    return result


def run_experiment(args) -> int:
    names = list(dict.fromkeys(args.strategies))
    unknown = sorted(set(names) - set(STRATEGIES))
    if unknown:
        raise ValueError(f"Estrategias desconocidas: {unknown}")
    validate_seeds(args.seeds)
    if args.decision_days is not None:
        changed = [name for name in names
                   if STRATEGIES[name].native_decision_days != args.decision_days]
        if changed and not args.acknowledge_frequency_override:
            raise ValueError(
                "--decision-days cambia la frecuencia nativa de " + ", ".join(changed)
                + "; añada --acknowledge-frequency-override para etiquetarlo como otro experimento"
            )
    if args.comparison_mode == "common-capabilities":
        groups = {STRATEGIES[name].group for name in names}
        if groups != {"portable"}:
            raise ValueError("common-capabilities sólo admite políticas portables")
        if args.decision_days is None and len({STRATEGIES[n].native_decision_days for n in names}) > 1:
            raise ValueError("common-capabilities requiere un --decision-days explícito")

    artifact_root = ensure_outside_repository(args.artifact_root, "artifact-root")
    output_root = ensure_outside_repository(args.output_root, "output-root")
    _psutil_version, psutil_error = module_version("psutil")
    if psutil_error:
        raise ValueError(
            "psutil es necesario para aplicar el límite de memoria: " + psutil_error
        )
    preflight = run_preflight(names, artifact_root)
    run_dir = output_root / args.run_id
    manifest = create_or_load_manifest(run_dir, args, names, artifact_root, preflight)
    runnable = [name for name in names if manifest["strategy_preflight"][name]["runnable"]]
    blocked = [name for name in names if name not in runnable]
    if blocked:
        print("Bloqueadas: " + ", ".join(blocked), file=sys.stderr)
    if not runnable:
        aggregate_run(run_dir)
        return 2

    jobs = [
        make_job(args, manifest, name, scenario, env_seed, policy_seed)
        for env_seed in args.seeds
        for scenario in args.scenarios
        for policy_seed in args.policy_seeds
        for name in runnable
    ]
    began = time.monotonic()
    completed_this_call = 0
    status_counts: dict[str, int] = {}
    for job in jobs:
        if completed_this_call >= args.max_episodes:
            break
        if time.monotonic() - began >= args.max_wall_seconds:
            break
        result_path = run_dir / "episodes" / f"{job['job_id']}.json"
        job_path = run_dir / "jobs" / f"{job['job_id']}.json"
        job["result_path"] = str(result_path)
        if result_path.exists():
            existing = validate_existing_result(result_path, job)
            if existing.get("status") == "complete" or not args.retry_errors:
                status_counts["resumed_skip"] = status_counts.get("resumed_skip", 0) + 1
                continue
        atomic_json(job_path, job)
        command = [
            sys.executable, "-B", "-m", "evaluacion_comparativa.runner",
            "_episode", "--job-file", str(job_path),
        ]
        environment = os.environ.copy()
        environment.update({
            "PYTHONDONTWRITEBYTECODE": "1", "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
        })
        try:
            process = subprocess.run(
                command, cwd=PROJECT_ROOT, env=environment,
                capture_output=True, text=True, timeout=args.max_episode_seconds,
            )
            if not result_path.exists():
                atomic_json(result_path, {
                    "schema_version": SCHEMA_VERSION, "status": "error",
                    "run_id": args.run_id, "manifest_id": manifest["manifest_id"],
                    "job_id": job["job_id"], "strategy": job["strategy"],
                    "group": STRATEGIES[job["strategy"]].group,
                    "scenario": job["scenario"], "environment_seed": job["environment_seed"],
                    "policy_seed": job["policy_seed"], "error_type": "ChildProcessError",
                    "error": f"exit={process.returncode}; stderr={process.stderr[-2000:]}",
                    "completed_utc": utc_now(),
                })
        except subprocess.TimeoutExpired:
            atomic_json(result_path, {
                "schema_version": SCHEMA_VERSION, "status": "timeout",
                "run_id": args.run_id, "manifest_id": manifest["manifest_id"],
                "job_id": job["job_id"], "strategy": job["strategy"],
                "group": STRATEGIES[job["strategy"]].group,
                "scenario": job["scenario"], "environment_seed": job["environment_seed"],
                "policy_seed": job["policy_seed"],
                "error": f"timeout duro de {args.max_episode_seconds} segundos",
                "completed_utc": utc_now(),
            })
        result = json.loads(result_path.read_text(encoding="utf-8"))
        status = result.get("status", "invalid")
        status_counts[status] = status_counts.get(status, 0) + 1
        completed_this_call += 1

    summary = aggregate_run(run_dir)
    print(json.dumps({
        "run_dir": str(run_dir), "executed_this_call": completed_this_call,
        "status_counts": status_counts, "blocked": blocked,
        "valid_episodes": summary["valid_episode_count"],
        "paired_comparison_complete": summary["paired_comparison_complete"],
    }, ensure_ascii=False, indent=2))
    return 0


def result_csv_row(row: dict) -> dict:
    return {
        key: value for key, value in row.items()
        if isinstance(value, (str, int, float, bool)) or value is None
    }


def strategy_summary(rows: list[dict]) -> dict:
    survival = [float(row["restricted_survival_days"]) for row in rows]
    return {
        "episodes": len(rows),
        "restricted_survival_mean": statistics.mean(survival),
        "restricted_survival_median": statistics.median(survival),
        "restricted_survival_sample_sd": statistics.stdev(survival) if len(survival) > 1 else 0.0,
        "censored_fraction": statistics.mean(bool(row["censored"]) for row in rows),
        "food_unmet_dwarf_days_mean": statistics.mean(row["food_unmet_dwarf_days"] for row in rows),
        "hydration_unmet_dwarf_days_mean": statistics.mean(row["hydration_unmet_dwarf_days"] for row in rows),
        "drinks_produced_mean": statistics.mean(row["drinks_produced"] for row in rows),
        "actions_rejected_total": sum(row["actions_rejected"] for row in rows),
        "pending_orders_total": sum(row["pending_orders_total"] for row in rows),
        "wall_seconds_total": sum(row["wall_seconds"] for row in rows),
        "cpu_seconds_total": sum(row["cpu_seconds"] for row in rows),
        "search_transitions_total": sum(row["search_transitions"] for row in rows),
        "all_parameters_unchanged": all(row.get("parameters_unchanged") for row in rows),
        "decision_days": sorted({row["decision_days"] for row in rows}),
    }


def aggregate_run(run_dir: Path) -> dict:
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    valid: list[dict] = []
    invalid: list[dict] = []
    seen_jobs = set()
    for path in sorted((run_dir / "episodes").glob("*.json")):
        try:
            row = json.loads(path.read_text(encoding="utf-8"))
            if row.get("schema_version") != SCHEMA_VERSION:
                raise ValueError("schema_version incompatible")
            if row.get("manifest_id") != manifest["manifest_id"]:
                raise ValueError("manifest_id incompatible")
            if row.get("job_id") != path.stem:
                raise ValueError("job_id no coincide con el nombre")
            if row["job_id"] in seen_jobs:
                raise ValueError("job_id duplicado")
            seen_jobs.add(row["job_id"])
            if row.get("status") != "complete" or not row.get("parameters_unchanged"):
                invalid.append({"file": str(path), "status": row.get("status"),
                                "error": row.get("error")})
            else:
                valid.append(row)
        except Exception as exc:
            invalid.append({"file": str(path), "status": "invalid",
                            "error": f"{type(exc).__name__}: {exc}"})

    selected = manifest["experiment"]["strategies"]
    scenarios = manifest["experiment"]["scenarios"]
    env_seeds = manifest["experiment"]["environment_seeds"]
    policy_seeds = manifest["experiment"]["policy_seeds"]
    complete_index = {
        (row["strategy"], row["scenario"], row["environment_seed"], row["policy_seed"])
        for row in valid
    }
    incomplete = []
    for group in GROUPS:
        expected_names = [name for name in selected if STRATEGIES[name].group == group]
        if not expected_names:
            continue
        for scenario in scenarios:
            for env_seed in env_seeds:
                for policy_seed in policy_seeds:
                    missing = [name for name in expected_names
                               if (name, scenario, env_seed, policy_seed) not in complete_index]
                    if missing:
                        incomplete.append({
                            "group": group, "scenario": scenario,
                            "environment_seed": env_seed, "policy_seed": policy_seed,
                            "missing_strategies": missing,
                        })

    grouped: dict[str, dict[str, list[dict]]] = {group: {} for group in GROUPS}
    for row in valid:
        grouped[row["group"]].setdefault(row["strategy"], []).append(row)
    summaries = {
        group: {name: strategy_summary(rows) for name, rows in strategies.items()}
        for group, strategies in grouped.items()
    }
    result = {
        "schema_version": SCHEMA_VERSION,
        "run_id": manifest["run_id"],
        "manifest_id": manifest["manifest_id"],
        "generated_utc": utc_now(),
        "valid_episode_count": len(valid),
        "invalid_episode_count": len(invalid),
        "invalid_episodes": invalid,
        "groups": summaries,
        "paired_comparison_complete": not incomplete,
        "incomplete_pairs": incomplete,
        "aggregation_rule": "sólo status=complete, schema/manifiesto válidos y parámetros sin cambios",
    }
    atomic_json(run_dir / "aggregate.json", result)
    atomic_json(run_dir / "incomplete_pairs.json", incomplete)
    atomic_csv(run_dir / "episodes_valid.csv", [result_csv_row(row) for row in valid])
    return result


def add_common_run_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--artifact-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--strategies", nargs="+", choices=tuple(STRATEGIES),
                        default=list(DEFAULT_STRATEGIES))
    parser.add_argument("--scenarios", nargs="+", default=["scarce_drinks"])
    parser.add_argument("--seeds", nargs="+", type=int, default=[42])
    parser.add_argument("--policy-seeds", nargs="+", type=int, default=[0])
    parser.add_argument("--horizon-days", type=int, default=84)
    parser.add_argument("--decision-days", type=int)
    parser.add_argument("--acknowledge-frequency-override", action="store_true")
    parser.add_argument("--comparison-mode", choices=("frozen-systems", "common-capabilities"),
                        default="frozen-systems")
    parser.add_argument("--difficulty", choices=("easy", "normal", "hard", "brutal"),
                        default="normal")
    parser.add_argument("--enemies", choices=("off", "low", "normal", "high"),
                        default="off")
    parser.add_argument("--randomized-start", action="store_true")
    parser.add_argument("--search-simulations", type=int, default=24)
    parser.add_argument("--search-depth", type=int, default=12)
    parser.add_argument("--max-episodes", type=int, default=1000)
    parser.add_argument("--max-wall-seconds", type=float, default=3600)
    parser.add_argument("--max-episode-seconds", type=float, default=300)
    parser.add_argument("--max-memory-mb", type=int, default=1024)
    parser.add_argument("--max-decisions", type=int, default=10000)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--retry-errors", action="store_true")


def validate_positive(args) -> None:
    for name in (
        "horizon_days", "search_simulations", "search_depth", "max_episodes",
        "max_wall_seconds", "max_episode_seconds", "max_memory_mb", "max_decisions",
    ):
        if getattr(args, name) <= 0:
            raise ValueError(f"{name} debe ser positivo")
    if args.decision_days is not None and not 1 <= args.decision_days <= 28:
        raise ValueError("decision_days debe estar entre 1 y 28")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    preflight_parser = sub.add_parser("preflight", help="comprobar fuentes, dependencias y modelos")
    preflight_parser.add_argument("--artifact-root", type=Path, required=True)
    preflight_parser.add_argument("--strategies", nargs="+", choices=tuple(STRATEGIES),
                                  default=list(DEFAULT_STRATEGIES))
    preflight_parser.add_argument("--json-output", type=Path)

    run_parser = sub.add_parser("run", help="ejecutar o reanudar episodios acotados")
    add_common_run_arguments(run_parser)

    aggregate_parser = sub.add_parser("aggregate", help="reconstruir agregados verificados")
    aggregate_parser.add_argument("--run-dir", type=Path, required=True)

    child_parser = sub.add_parser("_episode")
    child_parser.add_argument("--job-file", type=Path, required=True)

    args = parser.parse_args(argv)
    if args.command == "_episode":
        return child_episode(args.job_file)
    if args.command == "aggregate":
        result = aggregate_run(args.run_dir.resolve())
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.command == "preflight":
        root = ensure_outside_repository(args.artifact_root, "artifact-root")
        result = run_preflight(args.strategies, root)
        if args.json_output:
            output = ensure_outside_repository(args.json_output, "json-output")
            atomic_json(output, result)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if all(row["runnable"] for row in result["strategies"].values()) else 2
    validate_positive(args)
    return run_experiment(args)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, FileNotFoundError, FileExistsError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
