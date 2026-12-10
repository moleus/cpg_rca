"""Merge per-job result files into one JSON and one Markdown table."""
from __future__ import annotations

import json
from pathlib import Path
import sys


def main(folder: str, output: str):
    merged, lines = {}, []
    for path in sorted(Path(folder).rglob("e*-RE*.json")):
        result = json.loads(path.read_text())
        merged[path.stem] = {key: value for key, value in result.items() if key != "cases"}
        lines.append(f"\n### {result['experiment']['id']} {result['experiment']['title']} / {result['dataset']}"
                     f" ({result.get('seconds')} s)\n")
        if "summary" in result:
            lines.append("| variant | top1 | 95% CI | top3 | MRR | macro top1 | d top1 vs base | +/- | sep AUROC | err |")
            lines.append("|---|---:|---|---:|---:|---:|---:|---|---:|---:|")
            for name, e in result["summary"].items():
                vs = e.get("vs_baseline")
                delta = f"{vs['delta_top1']:+.3f} [{vs['ci'][0]:+.2f},{vs['ci'][1]:+.2f}]" if vs else "base"
                wins = f"{vs['better']}/{vs['worse']}" if vs else ""
                sep = e.get("separation_auroc")
                lines.append(f"| {name} | {e['top1']:.3f} | {e['top1_ci'][0]:.2f}-{e['top1_ci'][1]:.2f} | {e['top3']:.3f} |"
                             f" {e['mrr']:.3f} | {e['macro_top1']:.3f} | {delta} | {wins} |"
                             f" {'' if sep is None else format(sep, '.2f')} | {e['errors']} |")
        if result.get("errors"):
            lines.append("\nErrors: " + "; ".join(result["errors"][:3]))
        if "custom" in result:
            lines.append("\n```json\n" + json.dumps(result["custom"], indent=1, default=str)[:6000] + "\n```")
    Path(output).mkdir(parents=True, exist_ok=True)
    (Path(output) / "lab-results.json").write_text(json.dumps(merged, indent=1) + "\n")
    (Path(output) / "lab-summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines)[:60000])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
