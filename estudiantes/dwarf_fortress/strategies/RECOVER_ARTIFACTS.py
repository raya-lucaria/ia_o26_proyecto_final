"""Read-only audit of the interrupted AlphaZero artifacts. Never repairs in place."""
import argparse
import hashlib
import json
from pathlib import Path


def audit_episode(path):
    row = json.loads(path.read_text(encoding="utf-8"))
    stem = path.stem
    if "_310" in stem:
        expected = f"_{row['scenario']}_{row['seed']}_{row['policy']}"
        if not stem.endswith(expected):
            raise ValueError(f"identity mismatch: {path.name}")
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    root = args.artifacts.resolve()
    result = {"checkpoints": {}, "final_3100": {"valid": [], "invalid": []},
              "demonstrations": {}}
    for relative in ("policy_value/model.pt", "neural_mcts/improved_v2.pt"):
        path = root / relative
        result["checkpoints"][relative] = (hashlib.sha256(path.read_bytes()).hexdigest()
                                             if path.exists() else None)
    for path in sorted((root / "neural_mcts").glob("evaluate_final_*_310*.json")):
        try:
            audit_episode(path)
            result["final_3100"]["valid"].append(path.name)
        except (ValueError, UnicodeError, KeyError) as error:
            result["final_3100"]["invalid"].append({"file": path.name, "error": str(error)})
    for folder, pattern in (("demonstrations", "demo_*.jsonl"),
                            ("neural_mcts", "demo_*_130*_puct.jsonl")):
        files = list((root / folder).glob(pattern))
        rows = 0
        failures = []
        for path in files:
            try:
                parsed = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
                if not parsed or len({(r["scenario"], r["seed"]) for r in parsed}) != 1:
                    raise ValueError("empty or mixed episode identity")
                rows += len(parsed)
            except (ValueError, UnicodeError, KeyError) as error:
                failures.append({"file": path.name, "error": str(error)})
        result["demonstrations"][folder] = {"files": len(files), "rows": rows,
                                              "failures": failures}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
