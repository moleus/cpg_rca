"""Open labels only after frozen Drain predictions have been saved."""

import argparse
import hashlib
import json
from pathlib import Path

from eval.ranking.score import evaluate


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--answers", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    payload = json.loads(args.predictions.read_text())
    answer_list = json.loads(args.answers.read_text())["answers"]
    labels = {row["case_id"]: {**row, "family": row["group"]} for row in answer_list}
    if len(labels) != len(answer_list):
        raise ValueError("Duplicate label ID")
    report = evaluate(payload["predictions"], labels, methods=("drain_jsd", "drain_change"))
    report["provenance"] = {
        "predictions_sha256": hashlib.sha256(args.predictions.read_bytes()).hexdigest(),
        "answers_sha256": hashlib.sha256(args.answers.read_bytes()).hexdigest(),
        "scorer_sha256": hashlib.sha256(Path(__file__).with_name("score.py").read_bytes()).hexdigest(),
        "score_wrapper_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "stage": "Separate label-based scoring after frozen predictions. Post-hoc secondary control.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report["aggregate"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
