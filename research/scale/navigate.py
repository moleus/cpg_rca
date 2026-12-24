"""Let a language model read code step by step: along graph links, or from a text ranking, with the same reading budget.

python navigate.py --input explore.jsonl --jira FILE --arm graph|text|both --cmd "claude ..." --out OUT.jsonl
Three calls per case: two rounds of opening methods (8 each), then the final order of ten.
"""

import argparse
import concurrent.futures
import json
from pathlib import Path

import llm

ROUND = 8
LISTED = {"text": ("flat", 80), "both": ("full", 40), "graph": (None, 0)}


def label(case, m):
    n = case["nodes"][str(m)]
    short = ".".join(n["name"].rsplit(".", 2)[-2:])
    return f"[{m}] {short}({', '.join(n['params'])}) {n['size']} lines"


def code(case, m, mark=0):
    n = case["nodes"][str(m)]
    at = f", failing line {mark}" if mark else ""
    return f"[{m}] {n['name']}  {n['path']}:{n['start']}{at}\n{n['code']}"


def neighbours(case, m, shown):
    out = []
    for relation, ids in case["links"].get(str(m), {}).items():
        new = [x for x in ids if x not in shown and str(x) in case["nodes"]]
        if new:
            out.append(f"  {relation}: " + "; ".join(label(case, x) for x in new))
            shown.update(new)
    return "\n".join(out)


def run(cmd, case, arm):
    seen = [int(m) for m in case["seen"]]
    listed, size = LISTED[arm]
    shown = set(seen)
    text = "Project: " + case["project"] + "\n\nObserved:\n" + llm.observation(case["description"], 5000) + "\n\nMethods seen in the stack or log:\n\n"
    text += "\n\n".join(code(case, m, case["seen"][str(m)]) for m in seen[:7])
    if arm != "text":
        text += "\n\nMethods linked to them in the code graph:\n" + "\n".join(f"{label(case, m)}\n{neighbours(case, m, shown)}" for m in seen[:7])
    if listed:
        top = [m for m in case["tops"][listed][:size] if m not in shown]
        shown.update(top)
        text += "\n\nMethods suggested by a ranker, best first:\n" + "\n".join(label(case, m) for m in top)
    cost, opened = 0, []
    for step in range(2):
        ask = (f"\n\nThe methods above are only where the failure shows; none of them is the cause. Choose up to {ROUND} other listed methods to open next, "
               'the ones that could contain the cause. Answer: {"open": [ids]}')
        answer, c, _ = llm.ask(cmd, text + ask)
        cost += c
        pick = [m for m in answer.get("open", []) if isinstance(m, int) and m in shown and m not in opened and m not in seen][:ROUND]
        opened += pick
        text += f"\n\nOpened in round {step + 1}:\n\n" + "\n\n".join(code(case, m) + ("\n" + neighbours(case, m, shown) if arm != "text" else "") for m in pick)
    final = ('\n\nOrder the ten listed methods most likely to be changed by the fix of this bug, most likely first. Methods seen in the stack or log are not '
             'allowed. A method does not have to be opened to be named. Answer: {"ids": [ids]}')
    answer, c, _ = llm.ask(cmd, text + final)
    order = [m for m in answer.get("ids", []) if isinstance(m, int) and m in shown and m not in seen]
    return list(dict.fromkeys(order)), opened, len(shown), cost + c


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--arm", required=True, choices=list(LISTED))
    p.add_argument("--cmd", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--jobs", type=int, default=5)
    p.add_argument("--limit", type=int, default=0)
    a = p.parse_args()
    done = {json.loads(x)["case"] for x in a.out.open()} if a.out.exists() else set()
    rows = [r for r in map(json.loads, a.input.open()) if r["case"] not in done]
    rows = rows[:a.limit] if a.limit else rows

    def one(r):
        for attempt in range(3):
            try:
                order, opened, shown, cost = run(a.cmd.split(), r, a.arm)
                return {"case": r["case"], "arm": "nav-" + a.arm, "list": LISTED[a.arm][0] or "full", "order": order, "opened": opened, "shown": shown,
                        "error": None, "cost": cost}
            except Exception as e:
                error = repr(e)[:200]
        return {"case": r["case"], "arm": "nav-" + a.arm, "list": LISTED[a.arm][0] or "full", "order": [], "opened": [], "shown": 0, "error": error, "cost": 0}
    with a.out.open("a") as out, concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        for x in pool.map(one, rows):
            out.write(json.dumps(x) + "\n")
            out.flush()


if __name__ == "__main__":
    main()
