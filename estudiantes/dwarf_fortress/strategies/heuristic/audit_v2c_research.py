"""Read-only integrity audit for the completed V2C optimization."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from strategies.heuristic.v2c_research import audit_optimization, load_protocol


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--protocol", type=Path,
        default=Path("strategies/heuristic/V2C_RESEARCH_PROTOCOL.json"),
    )
    parser.add_argument(
        "--optimization-dir", type=Path,
        default=Path("strategies/heuristic/results/v2c_optimization_nightly"),
    )
    args = parser.parse_args(argv)
    result = audit_optimization(
        args.optimization_dir, load_protocol(args.protocol)
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
