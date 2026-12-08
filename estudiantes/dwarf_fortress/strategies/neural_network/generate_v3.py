"""Transforma las etiquetas contrafactuales en ventajas relativas."""

import argparse
import gzip
import json
from collections import defaultdict
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    groups = defaultdict(list)

    with gzip.open(args.source, "rt", encoding="utf-8") as f:
        for line in f:
            record = json.loads(line)
            key = (
                record["episode_id"],
                record["decision_day"],
            )
            groups[key].append(record)

    assert all(len(group) == 5 for group in groups.values())

    Path(args.output).parent.mkdir(
        parents=True, exist_ok=True
    )

    count = 0

    with gzip.open(args.output, "wt", encoding="utf-8") as f:
        for group in groups.values():
            targets = [
                r["target_normalized"] for r in group
            ]
            average = sum(targets) / len(targets)

            for record in group:
                original = record["target_normalized"]

                record["original_target_normalized"] = original
                record["target_normalized"] = (
                    0.5 + 0.5 * (original - average)
                )

                f.write(json.dumps(record) + "\n")
                count += 1

    print("Estados:", len(groups))
    print("Ejemplos:", count)
    print("Dataset generado:", args.output)


if __name__ == "__main__":
    main()