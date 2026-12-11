"""Rank every case of a store with all variants and write scores-<tag>.parquet and aux-<tag>.json.

usage: python rank_run.py <store> <out> <tag> [labels_dir]
Without labels_dir no label file is read. With labels_dir the harness hides the telemetry of the
true service(s) before the rankers see the case (mask study); rankers still never see labels.
"""
import concurrent.futures as cf
import glob
import json
import sys
from pathlib import Path

import pandas as pd

from rank import load_static, rank_case

STATIC = Path(__file__).parent / "tt_source.json"


def one(args):
    folder, drop = args
    static = load_static(STATIC)
    scores, aux = rank_case(folder, static, drop)
    case = Path(folder).name
    rows = [(case, variant, svc, float(score)) for variant, values in scores.items()
            for svc, score in values.items() if score == score and abs(score) != float("inf")]
    return case, rows, aux


def main():
    store, out, tag = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    labels = {}
    if len(sys.argv) > 4:
        for path in glob.glob(f"{sys.argv[4]}/**/labels-*.json", recursive=True):
            labels.update(json.loads(Path(path).read_text()))
    out.mkdir(parents=True, exist_ok=True)
    jobs = [(str(p), tuple(labels.get(p.name, {}).get("service", ())) if labels else ()) for p in sorted(store.iterdir())
            if (p / "meta.json").exists()]
    rows, aux, errors = [], {}, {}
    with cf.ProcessPoolExecutor(4) as pool:
        futures = {pool.submit(one, job): job for job in jobs}
        for i, future in enumerate(cf.as_completed(futures)):
            job = futures[future]
            try:
                case, part, info = future.result()
                rows += part
                aux[case] = info
            except Exception as error:
                errors[Path(job[0]).name] = repr(error)[:300]
            if i % 50 == 0:
                print(i, len(jobs), flush=True)
    frame = pd.DataFrame(rows, columns=["case", "variant", "svc", "score"])
    frame["score"] = frame.score.astype("float32")
    for column in ("case", "variant", "svc"):
        frame[column] = frame[column].astype("category")
    frame.to_parquet(out / f"scores-{tag}.parquet", index=False)
    (out / f"aux-{tag}.json").write_text(json.dumps(aux))
    (out / f"errors-{tag}.json").write_text(json.dumps(errors))
    print("cases", len(aux), "errors", len(errors), "rows", len(frame))


if __name__ == "__main__":
    main()
