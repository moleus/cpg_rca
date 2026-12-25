"""Ask a language model to reorder candidates, with and without what the code graph knows.

python llm.py --packs DIR --tops FILE... --jira DIR --cases FILE --arm flat|full|graph|none --cmd "claude ..." --out OUT.jsonl
Prompts contain only public Jira text (observed lines, no prose) and Apache source code.
"""

import argparse
import concurrent.futures
import json
import re
import subprocess
from pathlib import Path

import observe

SYSTEM = ("You locate the root cause of a failure in a large Java project. You get what production shows: stack traces and log lines. "
          "You answer with JSON only.")
TASK = {
    "rank": ("Below are candidate methods from the exact source version that failed. Order the ten most likely to be changed by the fix of this bug, "
             "most likely first. The method that throws or logs is often only where the failure shows. "
             'Answer: {"ids": [..ten candidate numbers..]}'),
    "none": ('Name the ten methods of this project most likely to be changed by the fix of this bug, most likely first. '
             'Answer: {"methods": ["SimpleClass.method", ...]}'),
}


def observation(description, limit=7000):
    """Observed lines only: stack frames, exception headers, log records."""
    o = observe.parse(description)
    out = []
    for x in o["logs"][:40]:
        out.append("LOG " + ("TRACE DEBUG INFO WARN ERROR FATAL".split()[x["level"]]) + " " + (x["cls"] + ": " if x["cls"] and x["cls"] not in x["msg"][:80] else "") + x["msg"][:300])
    for b in o["blocks"][:6]:
        out.append(("Caused by: " if b["cause"] else "") + (b["exc"] or "stack") + (": " + b["msg"][:300] if b["msg"] else ""))
        out += [f"    at {c}.{m}({f}{':' + str(n) if n else ''})" for c, m, f, n in b["frames"][:25]]
    for t, m in o["headers"][:6]:
        if not any(t in x for x in out):
            out.append(t + ": " + m[:300])
    return "\n".join(out)[:limit]


def relations(g):
    """Graph features of one candidate in words."""
    out = []
    say = lambda name, limit, text: out.append(text) if g.get(name, 99) < limit else None
    say("g_dep_line", 30, "called on the failing line")
    say("g_dep_data", 30, "produces a value used on the failing line")
    say("g_dep_data_field", 30, "writes a field used on the failing line")
    say("g_dep_cond", 30, "called in a condition that guards the failing line")
    say("g_dep_cond_field", 30, "writes a field tested by a guarding condition")
    say("g_dep_log_data", 30, "produces a value printed in the log line")
    say("g_dep_log_cond", 30, "called in a condition that guards the log line")
    say("g_dep_log_cond_field", 30, "writes a field tested before the log line")
    if g.get("g_down_stack", 9) == 1:
        out.append("called by a stack method" + (" before the failing line" if g.get("g_dep_before", 30) < 30 else ""))
    if g.get("g_up_stack", 9) == 1:
        out.append("calls a stack method")
    if g.get("g_down_log", 9) == 1:
        out.append("called by a logging method")
    if g.get("g_up_log", 9) == 1:
        out.append("calls a logging method")
    if g.get("g_override", 0) > 0:
        out.append("overrides or is overridden by an observed method")
    if g.get("g_any", 9) == 0:
        out.append("itself observed")
    if not out:
        d = g.get("g_any", 9)
        out.append(f"{int(d)} calls away from the observed methods" if d < 9 else "no call path to the observed methods")
    return "; ".join(dict.fromkeys(out))


def prompt(arm, case, pack, top, description, size):
    head = f"Project: {case['project']}\n\nObserved:\n{observation(description)}\n\n"
    if arm == "none":
        return TASK["none"] + "\n\n" + head
    parts = []
    for i, m in enumerate(top[:size]):
        c = pack[str(m)]
        note = f"\nGraph: {relations(c["graph"])}" if arm == "graph" else ""
        parts.append(f"[{i + 1}] {c['name']}({', '.join(c['params'])})  {c['path']}:{c['start']}{note}\n{c['code'][:1500]}")
    return TASK["rank"] + "\n\n" + head + "Candidates:\n" + "\n\n".join(parts)


def ask(cmd, text):
    r = subprocess.run(cmd + ["--system-prompt", SYSTEM], input=text, capture_output=True, text=True, timeout=400)
    d = json.loads(r.stdout)
    if d.get("is_error") or not d.get("total_cost_usd"):
        raise RuntimeError("no answer: " + str(d.get("result"))[:120])
    m = re.search(r"\{.*\}", d["result"], re.S)
    return json.loads(m.group(0)) if m else {}, d.get("total_cost_usd", 0), d.get("modelUsage", {})


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, required=True, help="JSON lines: case, project, description, tops {arm: [ids]}, code, graph")
    p.add_argument("--arm", required=True)
    p.add_argument("--list", default="full", help="which candidate order to show")
    p.add_argument("--size", type=int, default=30)
    p.add_argument("--cmd", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--jobs", type=int, default=6)
    a = p.parse_args()
    done = {json.loads(x)["case"] for x in a.out.open()} if a.out.exists() else set()
    rows = [r for r in map(json.loads, a.input.open()) if r["case"] not in done]

    def one(r):
        top = r["tops"].get(a.list, [])
        text = prompt(a.arm, r, r["code"], top, r["description"], a.size)
        for attempt in range(3):
            try:
                answer, cost, usage = ask(a.cmd.split(), text)
                break
            except Exception as e:
                answer, cost, usage = {"error": repr(e)[:200]}, 0, {}
        order = []
        for i in answer.get("ids", []):
            if isinstance(i, int) and 1 <= i <= min(len(top), a.size) and top[i - 1] not in order:
                order.append(top[i - 1])
        return {"case": r["case"], "arm": a.arm, "list": a.list, "order": order, "methods": answer.get("methods", []), "error": answer.get("error"),
                "cost": cost, "model": list(usage)}
    with a.out.open("a") as out, concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        for x in pool.map(one, rows):
            if not x["error"]:
                out.write(json.dumps(x) + "\n")
                out.flush()


if __name__ == "__main__":
    main()
